import unittest
from unittest.mock import patch
from paired_glyphs import profile_index
from paired_reward_glyphs import candidate_details
from reviewed_yellow_shadow import DIGITS,numeric_index,numeric_candidate
from numeric_glyph_overlay import collect_overlay,compare_reward
from test_reviewed_06354_1716_foregrounds import cases

class ReviewedYellowShadowTests(unittest.TestCase):
    def test_fixed_records_match_validated_training_and_do_not_mutate_base(self):
        training=[(i,row,event[3]) for i,event,row,_,_ in cases() if i in (1,3,4,6)]
        original=profile_index('adena',180,9)
        saved={w:{bits:set(labels) for bits,labels in bucket.items()} for w,bucket in original.items()}
        overlay,report=collect_overlay(training)
        self.assertEqual(set(DIGITS),{(a['label'],a['width'],a['packed_hex'],a['sources'][0])
                                     for a in report['added']})
        self.assertEqual(numeric_index(),overlay)
        self.assertEqual(original,saved)
        label,w,bits,_=DIGITS[0]
        with self.assertRaises(TypeError):numeric_index()[w][bytes.fromhex(bits)]={'6'}
        for i,row,amount in training:
            self.assertIsNone(candidate_details(row,'adena')[0])
            self.assertEqual(numeric_candidate(row),((amount,),'candidate'))
        self.assertEqual(original,saved)

    def test_conflict_in_future_corpus_is_not_overwritten(self):
        label,w,bits,_=DIGITS[0]
        key=bytes.fromhex(bits)
        source={w:{key:{'6'}}}
        numeric_index.cache_clear()
        try:
            with patch('reviewed_yellow_shadow.profile_index',return_value=source):
                self.assertEqual(numeric_index()[w][key],{'6'})
                self.assertEqual(source,{w:{key:{'6'}}})
        finally:numeric_index.cache_clear()

    def test_shadow_matches_offline_overlay_for_all_retained_cash_rows(self):
        from test_06354_1716_numeric_controls import controls
        rows=[(i,row,event[3]) for i,event,row,_,_ in cases() if event[0]=='adena']
        overlay,_=collect_overlay([r for r in rows if r[0] in (1,3,4,6)])
        for i,row,amount in rows+list(controls()):
            with self.subTest(row=i):
                value,reason=numeric_candidate(row)
                self.assertEqual((value,reason),compare_reward(row,overlay))
                self.assertIn(value,(None,(amount,)))

    def test_shadow_counters_are_fixed_and_no_candidate_returned(self):
        import experimental_tahoma as experimental
        for expected,value,reason,outcome in (
            (None,(89,),'candidate','unconfirmed'),
            ((89,),(89,),'candidate','agree'),
            ((88,),(89,),'candidate','disagree'),
            (None,None,'number_no_common_segmentation','abstain'),
            (None,None,'private text','abstain'),
        ):
            with patch.object(experimental,'active',return_value=True),patch.object(experimental,'count') as count,patch(
                    'reviewed_yellow_shadow.numeric_candidate',return_value=(value,reason)) as reader:
                geometry=lambda:None
                self.assertIsNone(experimental.compare_reviewed_yellow_digits(None,expected,_geometry_for=geometry))
                reader.assert_called_once_with(None,_geometry_for=geometry)
                labels=[c.args[0] for c in count.call_args_list]
                self.assertIn('reviewed_yellow_digit_'+outcome,labels)
                self.assertTrue(all('private text' not in label for label in labels))
        with patch.object(experimental,'active',return_value=False),patch(
                'reviewed_yellow_shadow.numeric_candidate') as reader:
            self.assertIsNone(experimental.compare_reviewed_yellow_digits(None,None))
            reader.assert_not_called()

    def test_only_specific_baseline_abstention_schedules_shadow(self):
        import experimental_tahoma as experimental
        for kind,baseline,reason,expected_calls in (
            ('adena',None,'number_no_common_segmentation',1),
            ('adena',None,'number_ambiguous_segmentation',0),
            ('adena',None,'word_bounds',0),
            ('adena',(89,),'candidate',0),
            ('xp',None,'number_no_common_segmentation',0),
        ):
            with patch.object(experimental,'active',return_value=True),patch.object(experimental,'count'),patch(
                'paired_reward_glyphs.candidate_details',return_value=(baseline,reason)),patch(
                'expanded_reward_shadow.candidate_details',return_value=(None,'word_bounds')),patch.object(
                experimental,'compare_reviewed_yellow_digits') as shadow:
                experimental.compare_paired_reward(None,kind,None)
                self.assertEqual(shadow.call_count,expected_calls)
                if expected_calls:self.assertTrue(callable(shadow.call_args.kwargs['_geometry_for']))


    def test_fixed_name_shapes_match_offline_observations_and_replay(self):
        from reviewed_yellow_shadow import NAMES,name_index,name_candidate
        from yellow_name_overlay import build_name_overlay,compare_name
        from test_yellow_name_overlay import RED,BLUE,CROSS,BADGE
        rows=[(i,event,row) for i,event,row,_,_ in cases() if i in (7,12,13,15)]
        annotations=[(i,row,event[2],{**({0:RED} if i in (7,12) else {0:BLUE} if i==13 else {}),
                                    1:CROSS,2:BADGE}) for i,event,row in rows]
        saved={t:{w:{bits:set(labels) for bits,labels in bucket.items()}
                  for w,bucket in profile_index('adena',t,12).items()} for t in (180,195)}
        indexes,report=build_name_overlay(annotations)
        self.assertEqual(set(NAMES),{(a['threshold'],a['label'],a['width'],a['packed_hex'],tuple(a['sources']))
                                     for a in report['added']})
        for t in (180,195):
            self.assertEqual(name_index(t),indexes[t])
            self.assertEqual(profile_index('adena',t,12),saved[t])
        recovered=[]
        for i,event,row in rows:
            actual=name_candidate(row)
            self.assertEqual(actual,compare_name(row,indexes,alternate_prefix=True))
            if actual[0] is not None:
                self.assertEqual(actual[0],tuple(event[1:4]))
                recovered.append(i)
        self.assertEqual(recovered,[7,12,13])

    def test_name_shadow_is_role_scoped_and_non_authorizing(self):
        import experimental_tahoma as experimental
        candidate=('You','Red Cross Badge',1)
        for expected,value,reason,outcome in (
            (None,candidate,'candidate','unconfirmed'),
            (candidate,candidate,'candidate','agree'),
            (('You','Blue Cross Badge',1),candidate,'candidate','disagree'),
            (None,None,'height','abstain'),
            (None,None,'private name','abstain'),
        ):
            with patch.object(experimental,'active',return_value=True),patch.object(experimental,'count') as count,patch(
                    'reviewed_yellow_shadow.name_candidate',return_value=(value,reason)) as reader:
                layout=lambda:None
                self.assertIsNone(experimental.compare_reviewed_yellow_name(None,expected,_layout_for=layout))
                reader.assert_called_once_with(None,_layout_for=layout)
                labels=[c.args[0] for c in count.call_args_list]
                self.assertIn('reviewed_yellow_name_'+outcome,labels)
                self.assertTrue(all('private name' not in label and 'Cross Badge' not in label for label in labels))
        with patch.object(experimental,'active',return_value=False),patch(
                'reviewed_yellow_shadow.name_candidate') as reader:
            self.assertIsNone(experimental.compare_reviewed_yellow_name(None,None))
            reader.assert_not_called()


    def test_tracker_item_shadow_does_not_change_credited_result_or_ocr_count(self):
        from unittest.mock import Mock
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        from experimental_tahoma import compare_reviewed_yellow_name
        _,event,row,_,_=next(c for c in cases() if c[0]==12)
        text='You have obtained '+event[2]+'.'
        results=[]
        for evidence in (None,Mock()):
            with patch('tracker.tahoma_active',return_value=True),patch(
                    'experimental_tahoma.active',return_value=True),patch(
                    'experimental_tahoma.compare_reviewed_yellow_name',wraps=compare_reviewed_yellow_name) as shadow,patch(
                    'tracker.single_ocr',return_value=text) as ocr,patch('experimental_tahoma.count'):
                outcome=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True,evidence=evidence))
                results.append((outcome,ocr.call_count))
                if evidence is None:shadow.assert_not_called()
                else:
                    shadow.assert_called_once()
                    self.assertTrue(callable(shadow.call_args.kwargs['_layout_for']))
        self.assertEqual(results[0],results[1])

    def test_offline_composition_never_uses_alternate_context_for_digits(self):
        import numpy as np
        low=np.zeros((9,40),bool);high=low.copy()
        spans=[(i*8,i*8+4) for i in range(5)]
        geometry=lambda:((low,high,spans),'layout_verified')
        with patch('contextual_words.contextual_details',side_effect=[
                ('You','strict'),('have','independent_agreement'),('earned','strict'),('Adena.','strict')]) as context,patch(
                'reviewed_yellow_shadow.decode_masks_with_index',return_value=('78','verified')) as numeric:
            self.assertEqual(numeric_candidate(None,_geometry_for=geometry,alternate_context=True),((78,),'candidate'))
            self.assertEqual(context.call_count,4)
            numeric.assert_called_once()
            self.assertEqual(numeric.call_args.args[3],4)
        with patch('contextual_words.contextual_details',side_effect=[('You','strict'),('have','strict'),('earned','strict')]),patch(
                'reviewed_yellow_shadow.decode_masks_with_index',return_value=(None,'ambiguous_segmentation')):
            self.assertEqual(numeric_candidate(None,_geometry_for=geometry,alternate_context=True),(None,'number_ambiguous_segmentation'))

    def test_composition_preserves_training_and_fresh_cash_controls(self):
        from test_06354_1716_numeric_controls import controls
        from test_reviewed_06355_0415_foregrounds import cases as fresh
        from reviewed_native_audit import numeric_comparison
        historical=[(i,row,amount) for i,row,amount in controls()]
        historical.extend((i,row,event[3]) for i,event,row,_,_ in cases() if event[0]=='adena')
        recent=[(i,row,event[3]) for i,_,event,row,_,_ in fresh() if event[0]=='adena']
        for cohort,rows in [('historical',historical),('fresh',recent)]:
            for i,row,amount in rows:
                before=numeric_candidate(row)[0]
                after,reason=numeric_candidate(row,alternate_context=True)
                if before is not None:self.assertEqual(after,before)
                self.assertIn(after,(None,(amount,)),(cohort,i))
                print('numeric composition',cohort,i, 'correct' if after is not None else 'abstained',reason)
        for i,row,amount in recent:
            result=numeric_comparison(row,'adena',('adena','You','Adena',amount,0))
            self.assertEqual(result['reviewed_digit_context'],'correct' if numeric_candidate(row,alternate_context=True)[0] is not None else 'abstained')

    def test_four_policy_summary_preserves_joint_results_and_missing_readers(self):
        from reviewed_native_audit import numeric_composition_summary
        rows=[dict(kind='adena',status='compared',comparison=dict(paired='abstained',context_alternate='correct',
               reviewed_digit='abstained',reviewed_digit_context='correct')),
              dict(kind='adena',status='compared',comparison=dict(paired='correct',context_alternate='correct',
               reviewed_digit='correct')),
              dict(kind='adena',status='unavailable'),dict(kind='xp',status='compared',comparison={})]
        report=numeric_composition_summary(rows)
        self.assertEqual(report['rows'],3)
        self.assertEqual(report['comparable'],1)
        self.assertEqual(sum(x['count'] for x in report['counts']),3)
        self.assertTrue(any(x['reviewed_digit_context']=='unavailable' and x['paired']=='correct' for x in report['counts']))
