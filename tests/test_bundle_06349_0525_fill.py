"""05:25 bundle exact colour masks; digit pairs are decoder observations, not ground truth."""
import base64,json,zlib,unittest
import numpy as np
from vitals import _fill_from_mask,anchored_band_fraction,compatible_pair,paired_endpoint_fraction

DATA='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'

class Fill0525Tests(unittest.TestCase):
    def test_recorded_fill_and_anchored_comparison_preserve_existing_guards(self):
        from collections import Counter
        counts=Counter()
        for category,kind,pair,h,w,lo,mid,hi,fraction,anchor in json.loads(zlib.decompress(base64.b64decode(DATA))):
            masks=[np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool) for bits in (lo,mid,hi)]
            production=_fill_from_mask(masks[0])
            self.assertEqual(production,fraction)
            self.assertEqual(anchored_band_fraction(masks[0])[0],anchor)
            self.assertTrue(compatible_pair(pair,production) == (category=='success_controls'))
            counts[category]+=1
            if compatible_pair(pair,anchor):counts['anchor_'+category]+=1
        self.assertEqual(counts['history'],9)
        self.assertEqual(counts['missing_fill_history'],4)
        self.assertEqual(counts['success_controls'],8)
        self.assertEqual(counts['anchor_history'],6)
        self.assertEqual(counts['anchor_missing_fill_history'],0)
        self.assertEqual(counts['anchor_success_controls'],8)

    def test_paired_endpoint_research_on_latest_recorded_masks(self):
        from collections import Counter
        counts=Counter();distinct=set()
        for category,kind,pair,h,w,lo,mid,hi,fraction,anchor in json.loads(zlib.decompress(base64.b64decode(DATA))):
            masks=[np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool) for bits in (lo,mid)]
            candidate,reason=paired_endpoint_fraction(*masks)
            self.assertEqual(reason,'candidate')
            self.assertTrue(compatible_pair(pair,candidate),(kind,pair,candidate))
            counts[category]+=1
            distinct.add((category,kind,tuple(pair),h,w,lo,mid))
            self.assertEqual(_fill_from_mask(masks[0]),fraction)
        self.assertEqual(dict(counts),dict(history=9,missing_fill_history=4,success_controls=8))
        # Multiple relaxed-mask observations reuse the same stronger masks.
        # Report these as retained observations, not independent samples.
        print('0525 PAIRED ENDPOINT RESEARCH:',dict(counts), 'distinct paired masks:',len(distinct))
