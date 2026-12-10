import unittest
import numpy as np
from target_evidence_audit import audit


class TargetEvidenceAuditTests(unittest.TestCase):
    def test_geometry_and_retained_gaps_are_not_recognition(self):
        frames=[]
        for i in range(5):
            frame=np.zeros((14,30,3),np.uint8)
            if i in (1,2):frame[2:11,3:7]=255
            elif i==3:frame[0:9,3:7]=255
            elif i==4:frame[2:10,3:7]=255
            meta=dict(id=i+1,captured=f'2026-12-08T07:00:{[1,2,6,6,8][i]:02d}',
                      name=dict(left=0,top=0,width=30,height=14))
            frames.append((meta,frame))
        result=audit(frames)
        self.assertEqual(result['geometry'],dict(empty_threshold=1,native_geometry_candidate=2,
            edge_ink=1,native_8px_geometry_candidate=1))
        self.assertEqual(result['unique_name_crops'],4)
        self.assertEqual(result['retained_gaps_over_2_5_seconds'],1)
        self.assertEqual(result['nonmonotonic_timestamps'],1)
        self.assertTrue(result['details'][2]['repeated_name_pixels'])
        self.assertNotIn('target',result['geometry'])

    def test_empty_input(self):
        result=audit([])
        self.assertEqual(result['samples'],0)
        self.assertEqual(result['geometry'],{})

    def test_reviewed_geometry_uses_decoder_rules_without_decoding(self):
        from unittest.mock import patch
        from target_pairs_06357 import name_layout,analyze
        from target_tracking import target_name_mask_details
        frames=[]
        def add(frame):
            meta=dict(id=len(frames)+1,captured=f'2026-12-08T07:00:{len(frames):02d}',
                      name=dict(left=0,top=0,width=40,height=18))
            frames.append((meta,frame))
        def image(height,gap):
            f=np.zeros((18,40,3),np.uint8)
            f[2:2+height,3:6]=255
            f[2:2+height,6+gap:9+gap]=255
            return f
        add(image(8,3))  # Narrow profile word separator.
        add(image(8,9))  # Unsupported word spacing.
        add(image(10,4))
        add(image(10,9))
        f=image(8,3);f[2:10,3]=170;add(f)  # Low/high bounds disagree.
        add(image(11,3))
        with patch('target_pairs_06357.index',side_effect=AssertionError('must not decode')):
            r=audit(frames)
        self.assertEqual([d['geometry'] for d in r['details']],[
            'native_8px_geometry_candidate','native_8px_word_spacing',
            'native_10px_geometry_candidate','native_10px_word_spacing',
            'native_8px_threshold_bounds','unsupported_ink_height'])
        for frame,reason in ((frames[1][1],'word_spacing'),(frames[4][1],'threshold_bounds')):
            masks,why=target_name_mask_details(frame)
            self.assertEqual(name_layout(masks,why),(None,reason))
            self.assertEqual(analyze(masks,why)['reason'],reason)

    def test_retained_8px_controls_are_geometry_not_labels(self):
        from test_06357_target_vital_pairs import target
        from target_pairs_06357 import name_layout
        frames=[]
        for i in (551,560,562):
            low,high=target(i)
            self.assertIsNotNone(name_layout((low,high),'geometry_verified')[0])
            gray=np.zeros(low.shape,np.uint8);gray[low]=160;gray[high]=190
            frame=np.repeat(gray[:,:,None],3,axis=2)
            frames.append((dict(id=i,captured=f'2026-12-08T07:00:{len(frames):02d}',
                name=dict(left=0,top=0,width=125,height=18)),frame))
        r=audit(frames)
        self.assertEqual(r['geometry'],{'native_8px_geometry_candidate':3})
        self.assertTrue(all('candidate' not in d and 'name' not in d for d in r['details']))
