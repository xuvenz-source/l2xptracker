import unittest
import numpy as np
from native_status_evidence import ExactMissCache,LevelMissEvidence,MISS_REUSES,MAX_SAMPLES


class NativeStatusEvidenceTests(unittest.TestCase):
    def test_exact_negative_reuse_is_bounded_and_no_success_cached(self):
        a=np.zeros((12,20,3),np.uint8);cache=ExactMissCache()
        cache.remember(a,None)
        b=a.copy();b[0,0]=1
        self.assertFalse(cache.reuse(b))
        for _ in range(MISS_REUSES):self.assertTrue(cache.reuse(a))
        self.assertFalse(cache.reuse(a))
        cache.remember(a,20)
        self.assertFalse(cache.reuse(a))
        cache.remember(a,None);a[0,0]=9
        self.assertFalse(cache.reuse(a))

    def test_masks_are_detached_deduplicated_and_bounded(self):
        evidence=LevelMissEvidence()
        rgb=np.zeros((10,20,3),np.uint8);rgb[2,3]=130;rgb[3,4]=200
        evidence.observe(rgb);evidence.observe(rgb)
        before=evidence.report()
        self.assertEqual(before['thresholds'],[120,140])
        sample=before['samples'][0]
        self.assertEqual(sample['observations'],2)
        for mask,n in zip(sample['masks'],(2,1)):
            self.assertEqual(np.unpackbits(np.frombuffer(bytes.fromhex(mask),np.uint8)).sum(),n)
        for i in range(5):
            rgb[:]=0;rgb[1,i]=255;evidence.observe(rgb)
        self.assertEqual(len(evidence.report()['samples']),MAX_SAMPLES)
        self.assertEqual(before['samples'][0]['observations'],2)
        self.assertEqual(evidence.report()['counts']['observations'],7)
        evidence.observe(np.zeros((100,100,3),np.uint8))
        self.assertEqual(evidence.report()['counts']['unsupported_crop'],1)
        self.assertEqual(len(evidence.report()['samples']),MAX_SAMPLES)

if __name__=='__main__':unittest.main()
