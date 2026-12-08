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
            edge_ink=1,unsupported_ink_height=1))
        self.assertEqual(result['unique_name_crops'],4)
        self.assertEqual(result['retained_gaps_over_2_5_seconds'],1)
        self.assertEqual(result['nonmonotonic_timestamps'],1)
        self.assertTrue(result['details'][2]['repeated_name_pixels'])
        self.assertNotIn('target',result['geometry'])

    def test_empty_input(self):
        result=audit([])
        self.assertEqual(result['samples'],0)
        self.assertEqual(result['geometry'],{})
