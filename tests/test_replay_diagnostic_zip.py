"""Offline archive replay with exact OCR pixels, not ground-truth claims."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

from PIL import Image
import tracker
import experimental_tahoma
from chat_style import CUSTOM_COLOURS
from ocr_evidence import OcrEvidence,LINE_PROFILE,NUMERIC_PROFILE
from bundle_06348_1457_chat import cases as accepted_cases
from bundle_06348_1609_chat import cases as final_cases
from replay_diagnostic_zip import replay_archive,strict_ok,compare_outcome


class DiagnosticZipReplayTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/'original.zip'
        evidence=OcrEvidence()
        _,_,_,native=next(iter(accepted_cases()))
        source,kind,line,row,reads=next(c for c in final_cases() if c[0]==1)
        with patch.object(experimental_tahoma,'ENABLED',True),patch.object(experimental_tahoma,'_active',True):
            with patch('tracker.single_ocr',side_effect=AssertionError('native OCR')):
                self.assertEqual(len(list(tracker.configured_ocr_rows([native],CUSTOM_COLOURS,True,evidence))),1)
            with patch('tracker.single_ocr',side_effect=reads) as ocr:
                self.assertEqual(len(list(tracker.configured_ocr_rows([row],CUSTOM_COLOURS,True,evidence))),1)
                self.assertGreater(ocr.call_count,0)
        evidence.export(self.path,dict(colours=CUSTOM_COLOURS,templates=True))
        with zipfile.ZipFile(self.path) as archive:
            self.manifest=json.loads(archive.read('manifest.json'))
        self.ocr_sample=next(s for s in self.manifest['samples'] if s['passes'])
        self.pass_name=self.ocr_sample['folder']+'/'+self.ocr_sample['passes'][0]['image']

    def rewrite(self,filename,transform):
        target=self.root/filename
        with zipfile.ZipFile(self.path) as old,zipfile.ZipFile(target,'w') as new:
            for name in old.namelist():
                data=transform(name,old.read(name))
                if data is not None:new.writestr(name,data)
        return target

    def test_replays_native_and_ocr_with_exact_recorded_inputs(self):
        before=(experimental_tahoma.ENABLED,experimental_tahoma._active)
        with patch('tracker.pytesseract.image_to_string',side_effect=AssertionError('live OCR')):
            report=replay_archive(self.path,tahoma=True)
        self.assertEqual(report['rows'],2)
        self.assertTrue(strict_ok(report),report)
        self.assertEqual((experimental_tahoma.ENABLED,experimental_tahoma._active),before)
        for row in report['details']:
            self.assertEqual(row['requested_ocr'],row['matched_votes'])
            self.assertEqual(row['unused_votes'],0)
            self.assertEqual(row['matched_profile_votes'],row['matched_votes'])
            self.assertEqual(row['matched_legacy_votes'],0)
            self.assertIn(row['status'],('same_event','same_review','same_partial'))
            self.assertNotIn('text',row)
        self.assertGreater(sum(r['matched_votes'] for r in report['details']),0)
        text=json.dumps(report)
        for sample in self.manifest['samples']:
            self.assertNotIn(sample['text'],text)

    def test_reviewed_baseline_survives_unavailable_replay(self):
        from replay_diagnostic_zip import replay_sample
        with zipfile.ZipFile(self.path) as archive:
            sample=next(s for s in self.manifest['samples'] if s['passes'])
            expected=tracker.parse(next(c[2] for c in final_cases() if c[0]==1))
            self.assertIsNotNone(expected)
            label=dict(state='reward',event=list(expected))
            # Force a replay stop after baseline scoring.
            from replay_diagnostic_zip import ReplayStop
            with patch('replay_diagnostic_zip.sample_inputs',side_effect=ReplayStop('missing_recorded_vote')):
                result=replay_sample(archive,sample,CUSTOM_COLOURS,True,True,label=label)
        self.assertEqual(result['recorded_independent_status'],'reward_withheld')
        self.assertEqual(result['independent_status'],'replay_unavailable')
        self.assertEqual(result['status'],'missing_recorded_vote')

    def test_reviewed_labelled_report_separates_baseline_and_replay(self):
        import hashlib
        expected_native=tracker.parse(next(iter(accepted_cases()))[2])
        expected_review=tracker.parse(next(c[2] for c in final_cases() if c[0]==1))
        labels=dict(schema=1,sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),
                    labels={s['folder']:dict(state='reward',event=list(expected_review if s['passes'] else expected_native))
                            for s in self.manifest['samples']})
        report=replay_archive(self.path,tahoma=True,labels=labels)
        self.assertEqual(report['recorded_independent_counts'],{'correct':1,'reward_withheld':1})
        self.assertEqual(report['independent_counts'],{'correct':1,'reward_withheld':1})
        self.assertEqual(report['independent_transitions'],{'correct -> correct':1,'reward_withheld -> reward_withheld':1})

    def test_changed_ocr_pixels_never_reuse_recorded_text(self):
        def change(name,data):
            if name!=self.pass_name:return data
            with Image.open(io.BytesIO(data)) as image:
                image=image.copy()
            image.putpixel((0,0),0 if image.getpixel((0,0)) else 255)
            out=io.BytesIO();image.save(out,format='PNG')
            return out.getvalue()
        report=replay_archive(self.rewrite('changed.zip',change),tahoma=True)
        record=next(r for r in report['details'] if r['row']==self.ocr_sample['folder'])
        self.assertEqual(record['status'],'ocr_input_changed')
        self.assertEqual(record['matched_votes'],0)
        self.assertFalse(strict_ok(report))

    def test_missing_votes_and_resampling_change_fail_closed(self):
        for variant in ('missing','resampling'):
            def change(name,data):
                if name!='manifest.json':return data
                manifest=json.loads(data)
                sample=next(s for s in manifest['samples'] if s['folder']==self.ocr_sample['folder'])
                if variant=='missing':sample['passes']=[]
                else:sample['passes'][0]['nearest']=not sample['passes'][0]['nearest']
                return json.dumps(manifest).encode()
            report=replay_archive(self.rewrite(variant+'.zip',change),tahoma=True)
            record=next(r for r in report['details'] if r['row']==self.ocr_sample['folder'])
            self.assertEqual(record['status'],'missing_recorded_vote' if variant=='missing' else 'ocr_resampling_changed')
            self.assertEqual(record['matched_votes'],0)
            self.assertFalse(strict_ok(report))

    def test_rejects_duplicate_and_traversal_folders_without_extraction(self):
        def change(name,data):
            if name!='manifest.json':return data
            manifest=json.loads(data);manifest['samples'][0]['folder']='../outside'
            return json.dumps(manifest).encode()
        with self.assertRaises(ValueError):
            replay_archive(self.rewrite('traversal.zip',change),tahoma=True)
        target=self.root/'duplicate.zip'
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            with zipfile.ZipFile(target,'w') as archive:
                archive.writestr('manifest.json','{}')
                archive.writestr('manifest.json','{}')
        with self.assertRaises(ValueError):replay_archive(target,tahoma=True)
        self.assertFalse((self.root.parent/'outside').exists())

    def test_manifest_rejects_ambiguous_keys_and_nonfinite_constants(self):
        from replay_diagnostic_zip import validated_samples
        for i,raw in enumerate((
            b'{"samples":[],"samples":[]}',
            b'{"samples":[{"folder":"row-01","folder":"row-02"}]}',
            b'{"samples":[],"extra":NaN}',
            b'{"samples":[],"extra":{"value":Infinity}}',
        )):
            target=self.root/f'invalid-manifest-{i}.zip'
            with zipfile.ZipFile(target,'w') as archive:
                archive.writestr('manifest.json',raw)
            with self.subTest(i=i),zipfile.ZipFile(target) as archive:
                with self.assertRaises(ValueError):validated_samples(archive)
            with self.assertRaises(ValueError):replay_archive(target,tahoma=True)

    def test_label_loader_uses_strict_json_and_byte_limit(self):
        from replay_diagnostic_zip import load_labels
        target=self.root/'labels.json'
        for raw in (b'{"labels":{"row-01":null,"row-01":null}}',
                    b'{"labels":{"row-01":NaN}}',
                    b'{"labels":Infinity}',b' '*(256*1024+1),b''):
            target.write_bytes(raw)
            with self.assertRaises(ValueError):load_labels(target)
        target.write_text('{"schema":1,"sha256":"example","labels":{}}',encoding='utf-8')
        self.assertEqual(load_labels(target)['schema'],1)
        # The preflight size is not a substitute for a bounded read.
        target.write_bytes(b' '*(256*1024+1))
        from types import SimpleNamespace
        with patch('replay_diagnostic_zip.Path.stat',return_value=SimpleNamespace(st_size=10)):
            with self.assertRaises(ValueError):load_labels(target)

    def test_outcome_classification_distinguishes_recovery_and_regression(self):
        parse=tracker.parse
        old='You have earned 104 Adena.'
        same=[('template_line','You have obtained 104 Adena.')]
        different=[('line','You have earned 105 Adena.')]
        self.assertEqual(compare_outcome('line',old,same,parse),'same_event')
        self.assertEqual(compare_outcome('line',old,different,parse),'accepted_changed')
        self.assertEqual(compare_outcome('line',old,[],parse),'accepted_withheld')
        self.assertEqual(compare_outcome('uncertain:adena','unclear',same,parse),'candidate_recovery')

    def test_invalid_kind_is_redacted_and_empty_archive_is_not_strict_pass(self):
        def change(name,data):
            if name!='manifest.json':return data
            manifest=json.loads(data);manifest['samples'][0]['kind']='uncertain:private arbitrary value'
            return json.dumps(manifest).encode()
        report=replay_archive(self.rewrite('kind.zip',change),tahoma=True)
        self.assertEqual(report['details'][0]['status'],'invalid_recorded_sample')
        self.assertIsNone(report['details'][0]['previous_kind'])
        self.assertNotIn('private arbitrary value',json.dumps(report))
        empty=self.root/'empty.zip'
        with zipfile.ZipFile(empty,'w') as archive:
            archive.writestr('manifest.json',json.dumps(dict(samples=[],version='0.63.49')))
        result=replay_archive(empty,tahoma=False)
        self.assertEqual(result['rows'],0)
        self.assertFalse(strict_ok(result))

    def test_isolated_numeric_retry_replays_exact_prepared_pixels(self):
        import numpy as np
        # Exercise the real configured recovery and evidence-writing path
        # with a controlled strict geometry result, not a new native witness.
        row=np.zeros((19,345,3),np.uint8)
        row[5:14,10:160]=(255,255,0)
        crop=np.zeros((12,14),bool);crop[1:11,2:5]=True;crop[2:10,8:12]=True
        votes=['You have earned 66 Adena.','You have earned 86 Adena.','You have earned 66 Adena.']
        evidence=OcrEvidence()
        with patch.object(experimental_tahoma,'_active',False),patch(
                'tracker.strict_adena',return_value=(66,crop)),patch(
                'tracker.single_ocr',side_effect=votes),patch(
                'tracker.pytesseract.image_to_string',side_effect=['66','66']) as numeric:
            outcomes=list(tracker.configured_ocr_rows([row],CUSTOM_COLOURS,False,evidence))
        self.assertEqual(outcomes,[('template_line','You have earned 66 Adena.')])
        self.assertEqual(numeric.call_count,2)
        for call in numeric.call_args_list:
            self.assertEqual(call.kwargs,dict(config='--psm 8 -c tessedit_char_whitelist=0123456789',timeout=5))
        self.path=self.root/'numeric.zip'
        evidence.export(self.path,dict(colours=CUSTOM_COLOURS,templates=False))
        with zipfile.ZipFile(self.path) as archive:
            sample=json.loads(archive.read('manifest.json'))['samples'][0]
        self.assertEqual(len(sample['passes']),5)
        self.assertEqual(sample['ocr_pass_schema'],1)
        self.assertEqual([p['profile'] for p in sample['passes']],[LINE_PROFILE]*3+[NUMERIC_PROFILE]*2)
        with patch('tracker.strict_adena',return_value=(66,crop)),patch(
                'tracker.pytesseract.image_to_string',side_effect=AssertionError('live OCR')):
            report=replay_archive(self.path,tahoma=False)
            self.assertTrue(strict_ok(report),report)
            result=report['details'][0]
            self.assertEqual(result['matched_votes'],5)
            self.assertEqual(result['matched_numeric_votes'],2)
            self.assertEqual(result['status'],'same_event')
            # Identical row, but a changed prepared numeric pass must not
            # be permitted to borrow the recorded vote.
            numeric_name=sample['folder']+'/'+sample['passes'][3]['image']
            def changed(name,data):
                if name!=numeric_name:return data
                with Image.open(io.BytesIO(data)) as image:
                    image=image.copy()
                image.putpixel((0,0),0 if image.getpixel((0,0)) else 255)
                out=io.BytesIO();image.save(out,format='PNG')
                return out.getvalue()
            broken=replay_archive(self.rewrite('numeric-changed.zip',changed),tahoma=False)
        result=broken['details'][0]
        self.assertEqual(result['status'],'ocr_input_changed')
        self.assertEqual(result['matched_votes'],3)
        self.assertEqual(result['matched_numeric_votes'],0)
        self.assertFalse(strict_ok(broken))

    def test_strict_replay_preserves_previously_credited_partial_fields(self):
        xp='You have acquired 559 XP; SP unknown. [SP conflict: previous votes]'
        sp='You have acquired 25 SP; XP unknown. [XP conflict or unreadable: previous votes]'
        complete=[('template_line','You have acquired 559 XP and 25 SP.')]
        different_xp=[('line','You have acquired 459 XP and 25 SP.')]
        different_sp=[('line','You have acquired 559 XP and 24 SP.')]
        recovered=[('xp_recovered','You have acquired 559 XP and 25 SP. [SP majority: votes]')]
        for kind,old,bad in (('xp_partial',xp,different_xp),('sp_partial',sp,different_sp)):
            self.assertEqual(compare_outcome(kind,old,complete,tracker.parse),'candidate_recovery')
            self.assertEqual(compare_outcome(kind,old,recovered,tracker.parse),'candidate_recovery')
            self.assertEqual(compare_outcome(kind,old,bad,tracker.parse),'partial_changed')
            self.assertEqual(compare_outcome(kind,old,[],tracker.parse),'partial_withheld')
            changed_note=[(kind,old.replace('previous votes','new votes'))]
            self.assertEqual(compare_outcome(kind,old,changed_note,tracker.parse),'partial_preserved')
        self.assertEqual(compare_outcome('xp_partial',xp,[('sp_partial',sp)],tracker.parse),'partial_withheld')
        self.assertEqual(compare_outcome('xp_recovered',recovered[0][1],complete,tracker.parse),'same_event')
        for status in ('partial_changed','partial_withheld','invalid_recorded_sample'):
            self.assertFalse(strict_ok(dict(rows=1,details=[dict(status=status)])))

    def test_profile_mismatch_missing_declaration_and_legacy_replay(self):
        for variant,expected in (('changed','ocr_profile_changed'),
                                 ('missing','invalid_recorded_sample'),
                                 ('unknown','invalid_recorded_sample'),
                                 ('schema','invalid_recorded_sample'),
                                 ('legacy','same_event')):
            def change(name,data):
                if name!='manifest.json':return data
                manifest=json.loads(data)
                sample=next(s for s in manifest['samples'] if s['folder']==self.ocr_sample['folder'])
                if variant=='changed':sample['passes'][0]['profile']=NUMERIC_PROFILE
                elif variant=='missing':sample['passes'][0].pop('profile')
                elif variant=='unknown':sample['passes'][0]['profile']='unrecognised private config'
                elif variant=='schema':sample['ocr_pass_schema']=True
                else:
                    sample.pop('ocr_pass_schema')
                    for p in sample['passes']:p.pop('profile')
                return json.dumps(manifest).encode()
            with self.subTest(variant=variant):
                result=replay_archive(self.rewrite(variant+'.zip',change),tahoma=True)
                row=next(r for r in result['details'] if r['row']==self.ocr_sample['folder'])
                if variant=='legacy':
                    self.assertIn(row['status'],('same_event','same_review','same_partial'))
                    self.assertGreater(row['matched_legacy_votes'],0)
                    self.assertEqual(row['matched_profile_votes'],0)
                    self.assertTrue(strict_ok(result))
                else:
                    self.assertEqual(row['status'],expected)
                    self.assertEqual(row['matched_votes'],0)
                    self.assertFalse(strict_ok(result))
                    self.assertNotIn('unrecognised private config',json.dumps(result))

    def test_independent_semantics_distinguish_wrong_complete_and_partial_credit(self):
        from replay_diagnostic_zip import compare_label
        label=dict(state='reward',event=['xp','You','XP / SP',559,25])
        def check(results):
            return compare_label(label,results,tracker.parse,tracker.parse_xp_resolution)
        self.assertEqual(check([('line','You have acquired 559 XP and 25 SP.')]),'correct')
        self.assertEqual(check([('line','You have acquired 559 XP and 24 SP.')]),'wrong_credit')
        self.assertEqual(check([('xp_partial','You have acquired 559 XP; SP unknown. [SP conflict: previous votes]')]),'correct_partial')
        self.assertEqual(check([('xp_partial','You have acquired 459 XP; SP unknown. [SP conflict: previous votes]')]),'wrong_credit')
        self.assertEqual(check([('uncertain:xp','review')]),'reward_withheld')
        self.assertEqual(check([('line','You have acquired 559 XP and 25 SP.')]*2),'multiple_credits')
        for state,expected in (('non_reward','false_credit'),('unreadable','unreadable_credited')):
            self.assertEqual(compare_label(dict(state=state,event=None),
                [('line','You have earned 128 Adena.')],tracker.parse,tracker.parse_xp_resolution),expected)

    def test_independent_labels_are_archive_bound_and_do_not_expose_events(self):
        import hashlib
        from replay_diagnostic_zip import load_labels
        from replay_diagnostic_zip import ACCEPTED,PARTIAL
        # Retention order prioritises problematic rows, not accepted rows.
        accepted=next(s for s in self.manifest['samples'] if s['kind'] in ACCEPTED+PARTIAL)
        doc=dict(schema=1,sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),labels={
            accepted['folder']:dict(state='non_reward',event=None)})
        result=replay_archive(self.path,tahoma=True,labels=doc)
        self.assertEqual(result['independent_counts'],{'false_credit':1,'unlabelled':1})
        self.assertTrue(strict_ok(result)) # old output parity is NOT correctness
        self.assertNotIn(accepted['text'],json.dumps(result))
        with self.assertRaises(ValueError):
            replay_archive(self.path,tahoma=True,labels=dict(doc,sha256='0'*64))
        with self.assertRaises(ValueError):
            replay_archive(self.path,tahoma=True,labels=dict(doc,labels={'row-999':None}))
        path=self.root/'labels.json'
        path.write_text('{"schema":1,"schema":1}',encoding='utf-8')
        with self.assertRaises(ValueError):load_labels(path)

    def test_invalid_labels_reject_boolean_counts_and_incomplete_ground_truth(self):
        from replay_diagnostic_zip import validate_labels
        for event in (['adena','You','Adena',True,0],
                      ['xp','You','XP / SP',100,None],
                      ['item','You','Thread',0,0]):
            doc=dict(schema=1,sha256='digest',labels={'row-01':dict(state='reward',event=event)})
            with self.assertRaises(ValueError):validate_labels(doc,'digest',['row-01'])

    def test_independent_label_does_not_turn_incomplete_replay_into_withheld_reward(self):
        import hashlib
        def remove_vote(name,data):
            return None if name==self.pass_name else data
        broken=self.rewrite('missing-prepared-image.zip',remove_vote)
        doc=dict(schema=1,sha256=hashlib.sha256(broken.read_bytes()).hexdigest(),labels={
            self.ocr_sample['folder']:dict(state='non_reward',event=None)})
        result=replay_archive(broken,tahoma=True,labels=doc)
        self.assertEqual(result['independent_counts'],{'replay_unavailable':1,'unlabelled':1})
        self.assertFalse(strict_ok(result))

    def test_independent_safety_gate_requires_full_coverage_and_preserves_abstentions(self):
        from replay_diagnostic_zip import independent_ok
        safe=('correct','correct_partial','reward_withheld','non_reward_withheld','unreadable_withheld')
        for status in safe:
            self.assertTrue(independent_ok(dict(rows=1,details=[dict(independent_status=status)])))
        for status in ('wrong_credit','false_credit','multiple_credits','unparseable_credit',
                       'unreadable_credited','replay_unavailable','unlabelled'):
            self.assertFalse(independent_ok(dict(rows=1,details=[dict(independent_status=status)])))
        self.assertFalse(independent_ok(dict(rows=0,details=[])))
        self.assertFalse(independent_ok(dict(rows=1,details=[dict(status='same_event')])))
        self.assertFalse(independent_ok(dict(rows=2,details=[dict(independent_status='correct')])))

    def test_independent_safety_cli_requires_labels_and_fails_false_credit(self):
        import hashlib
        from unittest.mock import patch
        from replay_diagnostic_zip import main,ACCEPTED,PARTIAL
        accepted=next(s for s in self.manifest['samples'] if s['kind'] in ACCEPTED+PARTIAL)
        doc=dict(schema=1,sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),
                 labels={s['folder']:dict(state='non_reward',event=None) for s in self.manifest['samples']})
        path=self.root/'reviewed.json'
        path.write_text(json.dumps(doc),encoding='utf-8')
        args=[str(self.path),'--tahoma','on','--require-reviewed-safety']
        with patch('sys.stderr'):
            with self.assertRaises(SystemExit):main(args)
        with patch('builtins.print'):
            self.assertEqual(main(args+['--labels',str(path)]),1)

    def test_native_audit_requires_bound_labels_but_not_recorded_ocr_images(self):
        from reviewed_native_audit import audit_archive
        import hashlib
        doc=dict(schema=1,sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),
                 labels={s['folder']:dict(state='reward',event=['adena','You','Adena',123,0])
                         for s in self.manifest['samples']})
        with patch('tracker.pytesseract.image_to_string',side_effect=AssertionError('live OCR')),patch(
                'reviewed_native_audit.numeric_comparison',return_value={'native':'abstained'}) as compare:
            report=audit_archive(self.path,doc)
            self.assertEqual(report['rows'],2)
            self.assertEqual(compare.call_count,2)
            self.assertTrue(all(r['status']=='compared' for r in report['details']))
            changed=self.rewrite('without-ocr.zip',lambda name,data:None if name==self.pass_name else data)
            with self.assertRaises(ValueError):audit_archive(changed,doc)
            doc['sha256']=hashlib.sha256(changed.read_bytes()).hexdigest()
            self.assertEqual(audit_archive(changed,doc),report)

    def test_native_audit_marks_missing_raw_unavailable_and_omits_unlabelled_rows(self):
        from reviewed_native_audit import audit_archive
        import hashlib
        folder=self.ocr_sample['folder']
        changed=self.rewrite('without-raw.zip',lambda name,data:None if name==folder+'/raw.png' else data)
        doc=dict(schema=1,sha256=hashlib.sha256(changed.read_bytes()).hexdigest(),
                 labels={folder:dict(state='reward',event=['adena','You','Adena',123,0])})
        report=audit_archive(changed,doc)
        self.assertEqual({r['status'] for r in report['details']},{'unavailable','unlabelled'})

    def test_native_summary_counts_same_row_transitions_and_unavailable_separately(self):
        from reviewed_native_audit import comparison_summary,OUTCOMES
        rows=[dict(kind='adena',status='compared',comparison=dict(paired=a,context_alternate=b))
              for a in OUTCOMES for b in OUTCOMES]
        rows.extend([dict(kind='adena',status='unavailable'),
                     dict(kind='adena',status='compared',comparison={'paired':'correct'}),
                     dict(status='unlabelled'),
                     dict(kind='item',status='compared',comparison={'strict':'abstained','context_alternate':'correct'})])
        summary=comparison_summary(rows)
        self.assertEqual([r['kind'] for r in summary['transitions']],['adena','item'])
        adena,item=summary['transitions']
        self.assertEqual((adena['rows'],adena['comparable']),(18,9))
        counts={(r['baseline'],r['alternate']):r['count'] for r in adena['counts']}
        self.assertEqual(len(counts),16)
        self.assertEqual(counts['unavailable','unavailable'],2)
        self.assertEqual(counts['correct','unavailable'],2)
        self.assertEqual(counts['wrong','correct'],1)
        self.assertEqual(counts['abstained','correct'],1)
        self.assertEqual(item['counts'],[dict(baseline='abstained',alternate='correct',count=1)])
        for reader in summary['readers']:
            self.assertEqual(sum(reader[key] for key in OUTCOMES),reader['rows'])
        native=next(r for r in summary['readers'] if r['reader']=='native')
        self.assertEqual(native['unavailable'],18)

    def test_glyph_coverage_distinguishes_missing_audit_and_threshold_ambiguity(self):
        from reviewed_native_audit import glyph_coverage_summary
        rows=[
            dict(kind='xp',status='compared',capture_geometry='consistent',
                 comparison=dict(word_failures=[
                     dict(role='number',paired_reason='no_common_segmentation',
                          thresholds=dict(low='unique',high='ambiguous',relation='not_comparable'))])),
            dict(kind='xp',status='compared',capture_geometry='legacy_unavailable',
                 comparison=dict(word_failures=[])),
            dict(kind='xp',status='compared',capture_geometry='inconsistent',
                 comparison=dict(word_failures=None)),
            dict(kind='xp',status='unavailable')]
        report=glyph_coverage_summary(rows)
        geom=report['capture_geometry'][0]
        self.assertEqual(geom['rows'],4)
        self.assertEqual(geom['consistent'],1)
        self.assertEqual(geom['legacy_unavailable'],1)
        self.assertEqual(geom['inconsistent'],1)
        self.assertEqual(geom['unavailable'],1)
        tokens=report['token_profiles'][0]
        self.assertEqual(tokens['audited_rows'],2)
        self.assertEqual(tokens['unavailable_rows'],2)
        self.assertEqual(tokens['rows_with_failed_tokens'],1)
        self.assertEqual(tokens['failed_tokens'],1)
        self.assertEqual(tokens['categories'],[dict(role='number',reason='no_common_segmentation',
            low='unique',high='ambiguous',relation='not_comparable',count=1)])

    def test_glyph_coverage_keeps_colour_profiles_separate_and_redacts_categories(self):
        from reviewed_native_audit import glyph_coverage_summary
        rows=[dict(kind='item',status='compared',capture_geometry='private',
                   comparison=dict(word_failures=[],
                                   yellow_profile=dict(word_failures=[
                                       dict(role='private',paired_reason='private',
                                            thresholds=dict(low='private',high='missing'))])))]
        report=glyph_coverage_summary(rows)
        green,yellow=report['token_profiles']
        self.assertEqual((green['profile'],green['failed_tokens']),('green',0))
        self.assertEqual((yellow['profile'],yellow['failed_tokens']),('yellow',1))
        self.assertEqual(yellow['categories'],[dict(role='other',reason='other',
             low='unavailable',high='missing',relation='unavailable',count=1)])
        self.assertNotIn('private',json.dumps(report))
        self.assertEqual(glyph_coverage_summary([])['token_profiles'],[])

    def test_native_summary_uses_fixed_profiles_and_no_untrusted_values(self):
        from reviewed_native_audit import comparison_summary
        rows=[dict(kind='xp',status='compared',comparison={'paired':'wrong','context_alternate':'correct'}),
              dict(kind='consumable',status='compared',comparison={'strict':'correct','paired_line':'private-value'}),
              dict(kind='private-kind',status='compared',comparison={'private-reader':'correct'}),
              dict(kind='item',status='unavailable',comparison={'strict':'correct'})]
        summary=comparison_summary(rows)
        self.assertEqual(comparison_summary([]),dict(readers=[],transitions=[]))
        self.assertNotIn('private',json.dumps(summary))
        self.assertEqual([r['kind'] for r in summary['transitions']],['xp','item','consumable'])
        self.assertEqual(summary['transitions'][0]['counts'],[dict(baseline='wrong',alternate='correct',count=1)])
        self.assertEqual(summary['transitions'][1]['comparable'],0)
        self.assertEqual(summary['transitions'][2]['counts'],[dict(baseline='correct',alternate='unavailable',count=1)])
