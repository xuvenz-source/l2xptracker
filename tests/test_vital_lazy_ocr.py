"""Exact input and vote parity for lazy vital OCR preparation.

Synthetic RGB and scripted OCR outcomes only, never accuracy measurements.
"""
import unittest
from unittest.mock import patch,Mock
from itertools import product
import numpy as np
from vitals import _ocr_mask_stages,ocr_mask_inputs,vital_signature,read_vital_pair
from performance_stats import PerformanceStats

def reference(votes,short):
    """Independent direct list reference for the previous stage policy."""
    accepted=[]
    def add(value):
        if value in ('50/100','100/200'):accepted.append(value)
    def answer():
        return (50,100) if accepted==['50/100']*len(accepted) and len(accepted)>=2 else (
            (100,200) if accepted==['100/200']*len(accepted) and len(accepted)>=2 else None)
    for value in votes[:3]:add(value)
    result=answer()
    if result is not None or len(set(accepted))>1:return result,3
    for i in (3,4):
        add(votes[i])
        if len(set(accepted))>1:return None,i+1
        if short and i==3 and not accepted:return None,4
    return answer(),5

class LazyVitalOCRTests(unittest.TestCase):
    def test_staged_masks_match_eager_masks_and_exact_packed_bytes(self):
        rng=np.random.default_rng(6356)
        for width in (41,100,161):
            for pixels in (rng.integers(0,256,(12,width,3),dtype=np.uint8),
                           np.full((12,width,3),220,np.uint8),
                           np.zeros((12,width,3),np.uint8)):
                for key in (None,vital_signature(pixels),('invalid',)):
                    eager,bits=ocr_mask_inputs(pixels,key)
                    stages=list(_ocr_mask_stages(pixels,key))
                    self.assertEqual([len(s[0]) for s in stages],[3,2])
                    self.assertEqual(tuple(b for _,p in stages for b in p),bits)
                    # Independent pre-consolidation arithmetic reference,
                    # not merely a comparison of two shared helper paths.
                    center=pixels[:,max(0,width//2-50):min(width,width//2+50)].astype(np.int32)
                    r,g,b=center.transpose(2,0,1)
                    minimum=center.min(axis=2);spread=center.max(axis=2)-minimum
                    gray=(299*r+587*g+114*b)//1000
                    reference_masks=tuple((minimum>=t)&(spread<=45) for t in (115,140,100))+tuple((gray>=t)&(spread<=80) for t in (140,175))
                    for actual,expected in zip(eager,reference_masks):
                        np.testing.assert_array_equal(actual,expected)
                    for a,b in zip(eager,[m for masks,_ in stages for m in masks]):
                        np.testing.assert_array_equal(a,b)

    def test_raw_standard_success_and_conflict_never_compute_alternate_luminance(self):
        bar=np.zeros((12,100,3),np.uint8)
        for votes,expected in ((['50/100']*3,(50,100)),
                               (['50/100','100/200',''],None)):
            with patch('vitals._vital_gray',side_effect=AssertionError('unneeded luminance')),patch(
                    'pytesseract.image_to_string',side_effect=votes) as ocr:
                self.assertEqual(read_vital_pair(bar,.5,signature=vital_signature(bar)),expected)
                self.assertEqual(ocr.call_count,3)

    def test_packed_alternate_masks_are_unpacked_only_if_requested(self):
        import vitals
        bar=np.full((12,100,3),220,np.uint8)
        # Distinct packed identities to make the allocation count observable.
        shape=(12,100);size=150
        packed=tuple(bytes([i])*size for i in range(5))
        key=(shape,*packed)
        with patch('vitals.unpack_mask',wraps=vitals.unpack_mask) as unpack,patch(
                'pytesseract.image_to_string',return_value='50/100'):
            self.assertEqual(read_vital_pair(bar,.5,signature=key),(50,100))
            self.assertEqual([c.args[0] for c in unpack.call_args_list],list(packed[:3]))
        with patch('vitals.unpack_mask',wraps=vitals.unpack_mask) as unpack,patch(
                'pytesseract.image_to_string',side_effect=['','','','50/100','50/100']):
            self.assertEqual(read_vital_pair(bar,.5,signature=key),(50,100))
            self.assertEqual([c.args[0] for c in unpack.call_args_list],list(packed))

    def test_stage_vote_policy_reference_and_audit_parity(self):
        # Replace image construction, not the vote algorithm. All 243
        # possible sequences of the two compatible pairs and no pair.
        bar=np.zeros((12,40,3),np.uint8)
        prepared=Mock(width=40,height=12)
        for short in (False,True):
            for votes in product(('','50/100','100/200'),repeat=5):
                stats=PerformanceStats()
                expected,calls=reference(votes,short)
                with patch('vitals.performance',stats),patch(
                        'vitals.Image.fromarray',return_value=prepared),patch(
                        'vitals.ImageOps.expand',return_value=prepared),patch(
                        'pytesseract.image_to_string',side_effect=votes) as ocr:
                    actual=read_vital_pair(bar,.5,short_circuit=short)
                self.assertEqual((actual,ocr.call_count),(expected,calls),(votes,short))
                self.assertEqual(stats.vital_input_audit['ocr_calls'],calls)
                self.assertEqual(sum(stats.vital_pass_paths.values()),1)
                self.assertEqual(stats.operation('vital_ocr_standard_masks')['calls'],1)
                self.assertEqual(stats.operation('vital_ocr_alternate_masks')['calls'],int(calls>3))

    def test_actual_prepared_image_bytes_and_configs_match_eager_reference(self):
        from PIL import Image,ImageOps
        bar=np.random.default_rng(56).integers(0,256,(12,100,3),dtype=np.uint8)
        for key in (None,vital_signature(bar)):
            masks,_=ocr_mask_inputs(bar,key)
            expected=[]
            for i,mask in enumerate(masks):
                scale=6 if i<3 else 8
                im=Image.fromarray(np.where(mask,np.uint8(0),np.uint8(255)))
                im=ImageOps.expand(im.resize((im.width*scale,im.height*scale),Image.Resampling.LANCZOS),border=12,fill=255)
                expected.append((im.size,im.tobytes(),f'--psm {7 if i<3 else 8} -c tessedit_char_whitelist=0123456789/'))
            observed=[]
            def read(image,*,config,timeout):
                observed.append((image.size,image.tobytes(),config))
                self.assertEqual(timeout,2)
                return ''
            with patch('pytesseract.image_to_string',side_effect=read):
                self.assertIsNone(read_vital_pair(bar,.5,signature=key))
            self.assertEqual(observed,expected)


    def test_identical_packed_masks_share_unpack_but_not_ocr_configuration(self):
        import vitals
        bar=np.full((12,100,3),220,np.uint8)
        key=vital_signature(bar)
        self.assertEqual(len(key),6)
        self.assertEqual(len(set(key[1:])),1)
        configs=[]
        def read(im,*,config,timeout):
            configs.append((im.size,config))
            return ''
        with patch('vitals.unpack_mask',wraps=vitals.unpack_mask) as unpack,patch(
                'pytesseract.image_to_string',side_effect=read):
            self.assertIsNone(read_vital_pair(bar,.5,signature=key))
            unpack.assert_called_once()
        self.assertEqual(len(configs),5)
        self.assertEqual(len(set(configs[:3])),1)
        self.assertEqual(len(set(configs[3:])),1)
        self.assertNotEqual(configs[0],configs[-1])


    def test_mask_stage_timers_visible_in_resource_interval(self):
        from resource_monitor import ResourceMonitor
        stats=PerformanceStats();monitor=ResourceMonitor(True)
        bar=np.zeros((12,100,3),np.uint8)
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:None,gui=lambda:(None,None))
        with patch('vitals.performance',stats),patch('pytesseract.image_to_string',return_value='50/100'):
            self.assertEqual(read_vital_pair(bar,.5),(50,100))
        monitor.poll(stats,{},wall=.5,cpu=.2,memory=lambda:None,gui=lambda:(None,None))
        self.assertEqual(monitor.count,1)
        report=stats.report()['operations']
        self.assertEqual(report['vital_ocr_standard_masks']['calls'],1)
        self.assertEqual(report['vital_ocr_alternate_masks']['calls'],0)
        self.assertEqual(report['vital_ocr_standard_masks']['thread_cpu_samples'],1)
