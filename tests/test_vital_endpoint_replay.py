import base64,zlib,unittest
import numpy as np
from glyph_core import unpack_mask
from vital_endpoint_replay import symmetric_endpoint,packed_profile,inspect_observation,replay
from vitals import paired_endpoint_fraction

# Packed foreground only, actual 0.63.56 final report MP 168/252.
LOW='eJxjYCAXyB9gsP/////DBwcqHBwgQuw/WNiBQv8sJPg5OKDK/jM0AIX+H2dkPNwI0/lAQB4o9OOBgkWBAkSI+Q8TSOd/GQZ2Ph6oafUN7iChxw0MjxsaIEL8HxjqQTotBCQKBKCm/RPkBylrb2fnZ8bjXACpfzYZ'
HIGH='eJxjYMAAzB8b5P////+jzsJOwgAq9o+BESj0n7+N+RATVMj+AIM9UOjhgwMVDg4QIfYfLOxAoX82EvwSHFBl/xkaQDqPMzMeboQKyT8QAFvwQMGiQgFq5x8mkM7/MizscjwHIGL1De4goccNDY8bGyBC/B8Y6oFCfyoEJAoEYE6T5Acpa29n72duwPQNDAAAgmBF0w=='

def fixture():
    return tuple(unpack_mask(zlib.decompress(base64.b64decode(s)),12,155) for s in (LOW,HIGH))

def profile(mask,name):
    return dict(profile=name,packed_hex=np.packbits(mask).tobytes().hex(),
                row_counts=mask.sum(1).tolist(),column_counts=mask.sum(0).tolist())

class EndpointReplayTests(unittest.TestCase):
    def test_real_endpoint_disagreement_keeps_production_policy(self):
        low,high=fixture()
        self.assertEqual(paired_endpoint_fraction(low,high),(None,'endpoint_disagreement'))
        self.assertEqual(symmetric_endpoint(low,high),(101/155,'candidate'))

    def test_detached_noise_and_non_nested_masks_abstain(self):
        low,high=fixture()
        low[5,150]=high[5,150]=True
        self.assertEqual(symmetric_endpoint(low,high),(None,'detached_tail'))
        low,high=fixture()
        high[4,1]=False
        self.assertEqual(symmetric_endpoint(low,high),(None,'non_nested'))

    def test_packed_occupancy_and_padding(self):
        low,_=fixture()
        p=profile(low,'production')
        np.testing.assert_array_equal(packed_profile(p,12,155),low)
        p['row_counts'][0]+=1
        with self.assertRaises(ValueError):packed_profile(p,12,155)
        p=profile(low,'production');p['packed_hex']=p['packed_hex'][:-1]+'1'
        with self.assertRaises(ValueError):packed_profile(p,12,155)

    def test_repeated_observations_not_independent_and_numeric_conflicts(self):
        lo,hi=fixture()
        e=dict(fill_colour_comparison=dict(height=12,width=155,profiles=[
            profile(lo,'production'),profile(hi,'moderate'),profile(hi,'relaxed')]),
            thresholds=[dict(threshold=t,reason='verified',decoded_pair=[168,252]) for t in (140,175)])
        report=replay(dict(vital_native_misses=dict(history=dict(mp=[e,e]))))
        group=report['groups'][0]
        self.assertEqual(group['observations'],2)
        self.assertEqual(group['distinct_fill_and_pair'],1)
        self.assertEqual(group['symmetric'],{'compatible':2})
        e['thresholds'][1]['decoded_pair']=[167,252]
        row=inspect_observation(e,'history')
        self.assertIsNone(row['pair'])
        self.assertEqual(row['symmetric']['outcome'],'unlabelled')

if __name__=='__main__':unittest.main()
