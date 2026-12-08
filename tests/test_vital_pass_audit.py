"""Fixed-size per-pass OCR outcome diagnostics, no recognition policy changes."""
import unittest
from unittest.mock import patch
from performance_stats import PerformanceStats,VITAL_PASSES,VITAL_PASS_OUTCOMES
from vitals import read_vital_pair
from test_vital_responsiveness import digits

class VitalPassAuditTests(unittest.TestCase):
    def test_five_pass_outcomes_and_early_stop(self):
        stats=PerformanceStats()
        cases=(
            (['58/187','58/187','58/187'],(58,187)),
            (['58/187','100/187','bad',RuntimeError('timeout'),'58/187'],(58,187)),
            (['58/187','59/187','bad'],None),
        )
        for votes,expected in cases:
            with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=votes) as read:
                self.assertEqual(read_vital_pair(digits(),.31),expected)
                self.assertEqual(read.call_count,len(votes))
        report=stats.report()['vital_fallback']
        passes=report['pass_audit']['passes']
        self.assertEqual(tuple(passes),VITAL_PASSES)
        self.assertEqual([sum(row.values()) for row in passes.values()],[3]*5)
        self.assertEqual(passes['neutral_min_115']['compatible'],3)
        self.assertEqual(passes['neutral_min_140']['fill_mismatch'],1)
        self.assertEqual(passes['neutral_min_100']['unparseable'],2)
        self.assertEqual(passes['luminance_140']['runtime_error'],1)
        self.assertEqual(passes['luminance_175']['compatible'],1)
        self.assertEqual(passes['luminance_175']['not_run'],2)
        self.assertEqual(sum(sum(v for k,v in row.items() if k!='not_run') for row in passes.values()),11)
        self.assertEqual(report['input_audit']['ocr_calls'],11)

    def test_detached_fixed_labels_and_missing_fill(self):
        stats=PerformanceStats()
        before=stats.report()['vital_fallback']['pass_audit']
        for invalid in (None,('compatible',),('compatible','compatible','unknown'),('not_run',)*3,([],)*3):
            stats.record_vital_pass_audit(invalid)
        with patch('vitals.performance',stats):
            self.assertIsNone(read_vital_pair(digits(),None))
        self.assertEqual(stats.report()['vital_fallback']['pass_audit'],before)
        stats.record_vital_pass_audit(('compatible',)*3)
        report=stats.report()['vital_fallback']['pass_audit']
        report['passes'][VITAL_PASSES[0]]['compatible']=999
        self.assertEqual(stats.report()['vital_fallback']['pass_audit']['passes'][VITAL_PASSES[0]]['compatible'],1)
        self.assertEqual(set(report['passes'][VITAL_PASSES[0]]),set(VITAL_PASS_OUTCOMES))

    def test_each_successful_ocr_read_is_parsed_only_once(self):
        from vitals import parse_pair
        for values,expected,invocations,parses in (
            (['58/187']*3,(58,187),3,3),
            (['58/187','bad',RuntimeError('timeout'),'58/187','bad'],(58,187),5,4),
            (['58/187','59/187','bad'],None,3,3),
            (['100/187']*5,None,5,5),
        ):
            with self.subTest(values=values):
                stats=PerformanceStats()
                with patch('vitals.performance',stats),patch('vitals.parse_pair',wraps=parse_pair) as parse,patch('pytesseract.image_to_string',side_effect=values) as read:
                    self.assertEqual(read_vital_pair(digits(),.31),expected)
                    self.assertEqual(read.call_count,invocations)
                    self.assertEqual(parse.call_count,parses)
                self.assertEqual(stats.report()['vital_fallback']['input_audit']['ocr_calls'],invocations)

    def test_packed_fallback_inputs_match_original_preprocessing(self):
        import numpy as np
        from vitals import vital_masks,vital_signature,ocr_mask_inputs
        from test_native_vital_1536 import CASES
        from test_vital_miss_evidence import gray_for
        cases=[digits(),np.zeros_like(digits())]
        cases.extend(np.repeat(gray_for(data)[:,:,None],3,axis=2) for _,_,_,_,data in CASES)
        rng=np.random.default_rng(6346)
        cases.extend(rng.integers(0,256,(14,w,3),dtype=np.uint8) for w in (31,99,100,101,201))
        reused=raw=0
        for bar in cases:
            for view in (bar,bar[:,::-1],bar[::2,::2]):
                signature=vital_signature(view)
                expected=vital_masks(view)
                with patch('vitals.vital_masks',wraps=vital_masks) as original:
                    masks,packed=ocr_mask_inputs(view,signature)
                    if signature[0]=='raw':
                        raw+=1;original.assert_called_once()
                    else:
                        reused+=1;original.assert_not_called()
                        self.assertEqual(packed,signature[1:])
                    for actual,reference in zip(masks,expected):
                        np.testing.assert_array_equal(actual,reference)
                    self.assertEqual(packed,tuple(np.packbits(m).tobytes() for m in expected))
        self.assertGreater(reused,0)
        self.assertGreater(raw,0)

    def test_packed_inputs_preserve_ocr_images_votes_and_audits(self):
        from vitals import vital_signature
        bar=digits();signature=vital_signature(bar)
        self.assertNotEqual(signature[0],'raw')
        for votes in (['58/187']*3,['58/187','bad','bad','58/187','bad'],['58/187','59/187','bad']):
            outputs=[]
            for supplied in (None,signature):
                stats=PerformanceStats();images=[]
                responses=iter(votes)
                def ocr(image,**kwargs):
                    images.append((image.size,image.tobytes(),kwargs))
                    return next(responses)
                with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=ocr):
                    answer=read_vital_pair(bar,.31,signature=supplied)
                outputs.append((answer,images,stats.report()['vital_fallback']))
            self.assertEqual(*outputs)

    def test_raw_and_invalid_signature_shapes_recompute_masks(self):
        from vitals import vital_masks,ocr_mask_inputs
        bar=digits()
        for signature in (None,('raw',(1,2,3),b'x'),((1,2),)+(b'x',)*5,((bar.shape[0],100),)+(b'x',)*5):
            with patch('vitals.vital_masks',wraps=vital_masks) as original:
                ocr_mask_inputs(bar,signature)
                original.assert_called_once_with(bar)

    def test_unwinnable_last_pass_abstains_and_reports_separate_outcome(self):
        for last in ('58/187','100/187','bad',RuntimeError('timeout')):
            votes=['100/187','bad','100/187','bad',last]
            stats=PerformanceStats()
            with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=votes) as read:
                self.assertIsNone(read_vital_pair(digits(),.31,short_circuit=True))
                self.assertEqual(read.call_count,4)
            report=stats.report()['vital_fallback']
            self.assertEqual(report['outcomes']['insufficient_remaining_votes'],1)
            self.assertEqual(report['unwinnable_calls_skipped'],1)
            self.assertEqual(report['alternate_calls_skipped'],0)
            self.assertEqual(report['completed_attempts'],1)
            self.assertEqual(report['pass_audit']['passes']['luminance_175']['not_run'],1)
            self.assertEqual(report['input_audit']['ocr_calls'],4)

    def test_short_circuit_preserves_decision_for_every_five_vote_sequence(self):
        from itertools import product
        import numpy as np
        from PIL import Image
        mask=np.ones((12,10),bool)
        image=Image.new('L',(1,1))
        for votes in product(('58/187','59/187','100/187','bad'),repeat=5):
            answers=[];calls=[]
            for policy in (False,True):
                stats=PerformanceStats()
                with patch('vitals.performance',stats),patch('vitals.ocr_mask_inputs',return_value=((mask,)*5,(b'a',)*5)),patch('vitals.ImageOps.expand',return_value=image),patch('pytesseract.image_to_string',side_effect=votes) as read:
                    answers.append(read_vital_pair(digits(),.31,short_circuit=policy))
                    calls.append(read.call_count)
            self.assertEqual(*answers)
            self.assertLessEqual(calls[1],calls[0])
            self.assertLessEqual(calls[0]-calls[1],1)

    def test_joint_fallback_paths_distinguish_rescue_conflict_and_unwinnable(self):
        stats=PerformanceStats()
        cases=[
            (['58/187']*3,False,(58,187)),
            (['bad','bad','bad','58/187','58/187'],True,(58,187)),
            (['58/187','bad','bad','bad','58/187'],True,(58,187)),
            (['58/187','bad','bad','bad','59/187'],True,None),
            (['bad']*5,True,None)]
        for votes,policy,answer in cases:
            with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=votes):
                self.assertEqual(read_vital_pair(digits(),.31,short_circuit=policy),answer)
        report=stats.report()['vital_fallback']['pass_audit']
        paths={(r['standard_compatible'],r['alternate_compatible'],r['calls'],r['accepted']):r['attempts']
               for r in report['paths']}
        self.assertEqual(paths,{(3,0,3,True):1,(0,2,5,True):1,(1,1,5,True):1,
                                (1,1,5,False):1,(0,0,4,False):1})
        self.assertEqual(sum(r['calls']*r['attempts'] for r in report['paths']),22)
        report['paths'].clear()
        self.assertEqual(len(stats.report()['vital_fallback']['pass_audit']['paths']),5)

    def test_sparse_signature_avoids_luminance_without_changing_raw_identity(self):
        import numpy as np
        from vitals import vital_signature,_vital_center
        bar=np.zeros((12,155,3),np.uint8)
        bar[:,20:40]=(180,20,20)
        with patch('vitals._vital_gray',side_effect=AssertionError('unnecessary luminance')):
            for image in (bar,bar[:,::-1],bar.astype(np.int16)):
                crop=_vital_center(image)
                self.assertEqual(vital_signature(image),('raw',crop.shape,crop.tobytes()))

    def test_signature_sparse_boundaries_match_original_any_mask_rule(self):
        import numpy as np
        from vitals import vital_signature,vital_masks,_vital_center
        rng=np.random.default_rng(6355)
        images=[digits(),np.zeros((12,155,3),np.uint8)]
        for n in (0,19,20,21,100):
            for intensity in (139,140,174,175,255):
                image=np.zeros((12,100,3),np.uint8)
                image.reshape(-1,3)[:n]=intensity
                images.append(image)
        images.extend(rng.integers(0,256,(12,w,3),dtype=np.uint8) for w in (37,99,100,101,155))
        for image in images:
            for view in (image,image[:,::-1],image.astype(np.int16),image.astype(float)+.5):
                masks=vital_masks(view)
                crop=_vital_center(view)
                expected=(('raw',crop.shape,crop.tobytes()) if any(m.sum()<20 for m in masks) else
                          (masks[0].shape,*(np.packbits(m).tobytes() for m in masks)))
                self.assertEqual(vital_signature(view),expected)
