"""First prospective target evidence, exact luminance masks, not RGB/OCR accuracy."""
import base64,hashlib,json,zlib,unittest
from collections import Counter
from pathlib import Path
from unittest.mock import Mock
import numpy as np
from target_tracking import target_name_mask_details,target_name_masks,read_target_name
from target_replay import _validated_labels

FIXTURES=Path(__file__).parent/'fixtures'
def cases():
    data=json.loads((FIXTURES/'reviewed_target_06355_0902_masks.json').read_text())
    labels=json.loads((FIXTURES/'reviewed_target_06355_0902.json').read_text())
    if labels['sha256']!=data['source_sha256']:raise ValueError('Source binding')
    raw=zlib.decompress(base64.b64decode(data['packed_zlib_base64'],validate=True))
    if len(raw)!=18048 or hashlib.sha256(raw).hexdigest()!=data['mask_sha256']:
        raise ValueError('Target mask integrity')
    size=(18*125+7)//8
    for index,sample_id in enumerate(data['ids']):
        lo,hi=(np.unpackbits(np.frombuffer(raw[(index*2+j)*size:(index*2+j+1)*size],np.uint8),
               count=18*125).reshape(18,125).astype(bool) for j in (0,1))
        if np.any(hi&~lo):raise ValueError('Non-nested target mask')
        rgb=np.zeros((18,125,3),np.uint8);rgb[lo]=175;rgb[hi]=220
        yield sample_id,labels['labels'][str(sample_id)],rgb,lo,hi,data['red_row_27_counts'][index]

class FirstLiveTargetEvidenceTests(unittest.TestCase):
    def test_independent_labels_and_exact_target_geometry(self):
        counts=Counter()
        for i,label,rgb,lo,hi,_ in cases():
            masks,reason=target_name_mask_details(rgb)
            counts[label['state'],reason]+=1
            if label['state']=='target':
                self.assertEqual(label['name'],'Ol Mahum Captain')
                self.assertIsNotNone(masks)
                for actual,expected in zip(masks,(lo,hi)):
                    np.testing.assert_array_equal(actual,expected)
                self.assertFalse(np.array_equal(*masks))
                for mask in masks:
                    y,x=np.where(mask)
                    self.assertEqual((y.min(),y.max(),x.min(),x.max()),(6,15,9,103))
            else:self.assertIsNone(masks)
        self.assertEqual(counts,{('target','geometry_verified'):11,('no_target','empty'):20,
                                 ('unreadable','edge_pixels'):1})

    def test_no_target_and_overlay_are_rejected_before_ocr(self):
        for i,label,rgb,_,_,_ in cases():
            if label['state']=='target':continue
            reader=Mock(side_effect=AssertionError('unexpected OCR'))
            self.assertIsNone(read_target_name(rgb,ocr=reader),i)
            reader.assert_not_called()

    def test_verified_name_mask_calls_preserve_two_distinct_votes_without_health_authority(self):
        empty_red_target=[]
        for i,label,rgb,_,_,red in cases():
            if label['state']!='target':continue
            reader=Mock(return_value='Ol Mahum Captain')
            self.assertEqual(read_target_name(rgb,ocr=reader),'Ol Mahum Captain')
            self.assertEqual(reader.call_count,2)
            images=[np.asarray(c.args[0]) for c in reader.call_args_list]
            self.assertEqual(images[0].shape,(96,524))
            self.assertFalse(np.array_equal(*images))
            if not red:empty_red_target.append(i)
        self.assertEqual(empty_red_target,[79,80,81])

    def test_geometry_details_preserve_first_failing_threshold_and_public_contract(self):
        for rgb,reason in ((np.zeros((18,125,3),np.uint8),'empty'),
                           (np.full((18,125,3),255,np.uint8),'full'),
                           (np.zeros((2,3,3),np.uint8),'geometry')):
            self.assertEqual(target_name_mask_details(rgb),(None,reason))
            self.assertIsNone(target_name_masks(rgb))
        rgb=np.zeros((18,125,3),np.uint8);rgb[6:10,8:14]=175
        self.assertEqual(target_name_mask_details(rgb),(None,'empty'))
