"""Exact status-cache safety, expiry and independent confirmation tests."""
import unittest
from decimal import Decimal
from unittest.mock import Mock
from PIL import Image
from leveling import Progress
from status_read_cache import read_status_pair,STATUS_CACHE_SECONDS,STATUS_CACHE_MAX_BYTES,exact_pixels,status_context

def images():
    return {'level':Image.new('RGB',(18,17),(10,20,30)),
            'percent':Image.new('RGB',(80,14),(100,110,120))}

class StatusReadCacheTests(unittest.TestCase):
    def setUp(self):
        self.images=images()
        self.values=(20,Decimal('54.40'))
        self.reader=Mock(side_effect=lambda image,kind:self.values[0 if kind=='level' else 1])
        self.context=(1,2,3)
        self.level,self.percent,self.prior,self.hit=read_status_pair(self.images,self.context,None,None,100,self.reader)
        self.assertFalse(self.hit)
        self.assertEqual((self.level,self.percent),self.values)
        self.assertEqual(self.reader.call_count,2)
        self.reader.reset_mock()

    def test_exact_pixels_reuse_without_extending_deadline(self):
        copies={k:v.copy() for k,v in self.images.items()}
        for now in (101,105,109.99):
            lv,pct,witness,hit=read_status_pair(copies,self.context,self.prior,self.values,now,self.reader)
            self.assertEqual((lv,pct),self.values)
            self.assertTrue(hit)
            self.assertIs(witness,self.prior)
        self.reader.assert_not_called()
        _,_,witness,hit=read_status_pair(copies,self.context,self.prior,self.values,100+STATUS_CACHE_SECONDS,self.reader)
        self.assertFalse(hit)
        self.assertEqual(self.reader.call_count,2)
        self.assertNotEqual(witness.captured_at,self.prior.captured_at)

    def test_one_pixel_or_geometry_change_forces_both_reads(self):
        for kind in self.images:
            changed={k:v.copy() for k,v in self.images.items()}
            changed[kind].putpixel((0,0),(0,0,0))
            self.assertFalse(read_status_pair(changed,self.context,self.prior,self.values,101,self.reader)[3])
        changed=dict(self.images);changed['level']=Image.new('RGB',(17,18),(10,20,30))
        self.assertFalse(read_status_pair(changed,self.context,self.prior,self.values,101,self.reader)[3])
        self.assertEqual(self.reader.call_count,6)

    def test_pending_confirmation_changed_context_or_value_forces_fresh_read(self):
        for context,confirmed,stamp in ((self.context,None,101),((1,2,4),self.values,101),
                                          (self.context,(21,Decimal('1.00')),101),
                                          (self.context,self.values,99)):
            self.assertFalse(read_status_pair(self.images,context,self.prior,confirmed,stamp,self.reader)[3])
        self.assertEqual(self.reader.call_count,8)

    def test_partial_failure_never_produces_witness(self):
        self.values=(20,None)
        lv,pct,witness,hit=read_status_pair(self.images,self.context,None,None,101,self.reader)
        self.assertEqual((lv,pct),(20,None))
        self.assertIsNone(witness)
        self.assertFalse(hit)

    def test_memory_bound_and_non_rgb_bypass(self):
        for image in (Image.new('RGB',(STATUS_CACHE_MAX_BYTES//3+1,1)),Image.new('L',(18,17))):
            crops=dict(self.images,level=image)
            self.assertIsNone(exact_pixels(crops))
            _,_,witness,hit=read_status_pair(crops,self.context,self.prior,self.values,101,self.reader)
            self.assertIsNone(witness)
            self.assertFalse(hit)
        self.assertEqual(self.reader.call_count,4)

    def test_context_includes_all_capture_boundaries(self):
        target=Mock(hwnd=10,pid=20)
        regions={'level':dict(left=1,top=2,width=18,height=17),'percent':dict(left=30,top=40,width=80,height=14)}
        args=[1,2,target,regions,3,False,75]
        baseline=status_context(*args)
        for index,value in ((0,2),(1,3),(2,Mock(hwnd=11,pid=20)),(2,Mock(hwnd=10,pid=21)),
                            (3,dict(regions,level=dict(regions['level'],left=2))),(4,4),(5,True),(6,70)):
            changed=list(args);changed[index]=value
            self.assertNotEqual(status_context(*changed),baseline)
        regions['level']['left']=2
        self.assertNotEqual(status_context(*args),baseline)

    def test_pair_budget_preflight_does_not_serialize_uncacheable_inputs(self):
        from unittest.mock import patch
        # Each crop fits separately, but the pair does not.
        first=Image.new('RGB',(128,128))
        for second in (Image.new('RGB',(128,128)),Image.new('L',(18,17))):
            with self.subTest(mode=second.mode):
                crops={'level':first,'percent':second}
                with patch.object(first,'tobytes',wraps=first.tobytes) as first_bytes,patch.object(second,'tobytes',wraps=second.tobytes) as second_bytes:
                    self.reader.reset_mock()
                    lv,pct,witness,hit=read_status_pair(crops,self.context,self.prior,self.values,101,self.reader)
                    self.assertEqual((lv,pct),self.values)
                    self.assertIsNone(witness);self.assertFalse(hit)
                    first_bytes.assert_not_called();second_bytes.assert_not_called()
                    self.assertEqual(self.reader.call_count,2)

    def test_pair_at_exact_budget_can_still_produce_witness(self):
        from unittest.mock import patch
        crops={'level':Image.new('RGB',(8,8)),'percent':Image.new('RGB',(16,16))}
        size=3*(8*8+16*16)
        with patch('status_read_cache.STATUS_CACHE_MAX_BYTES',size):
            lv,pct,witness,hit=read_status_pair(crops,self.context,None,None,100,self.reader)
            self.assertEqual((lv,pct),self.values)
            self.assertIsNotNone(witness);self.assertFalse(hit)
            self.assertTrue(read_status_pair(crops,self.context,witness,self.values,101,self.reader)[3])
