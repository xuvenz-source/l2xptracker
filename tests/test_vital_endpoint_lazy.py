import unittest
from unittest.mock import patch
import numpy as np
from vitals import FillTrackReader,FILL_PROFILES,paired_endpoint_fraction,_fill_profile_mask,_fill_colour_channels

class LazyEndpointTests(unittest.TestCase):
    def test_weak_and_split_anchor_skip_moderate_mask(self):
        for kind,colour in (('hp',(180,20,20)),('mp',(10,20,180))):
            for mode in ('blank','weak','split'):
                bar=np.zeros((10,155,3),np.uint8)
                if mode=='weak':bar[:3,:80]=colour
                elif mode=='split':
                    bar[:3,:80]=colour;bar[5:8,:80]=colour
                reader=FillTrackReader(bar,kind)
                with patch('vitals._fill_profile_mask',wraps=_fill_profile_mask) as make:
                    self.assertEqual(reader.endpoint(),(None,'split_anchor' if mode=='split' else 'weak_anchor'))
                    self.assertEqual(reader.endpoint(),(None,'split_anchor' if mode=='split' else 'weak_anchor'))
                    self.assertEqual(make.call_count,1)
                    self.assertNotIn(FILL_PROFILES[kind][1],reader._masks)

    def test_lazy_endpoint_matches_public_validated_endpoint(self):
        rng=np.random.default_rng(6355)
        for kind,colour in (('hp',(180,20,20)),('mp',(10,20,180))):
            for h in (5,10,12,26):
                for w in (65,155,512):
                    samples=[rng.integers(0,256,(h,w,3),dtype=np.uint8)]
                    for end in (0,5,w//2,w):
                        bar=np.zeros((h,w,3),np.uint8);bar[:,:end]=colour
                        samples.append(bar)
                        detached=bar.copy();detached[:,-5:]=colour
                        samples.append(detached)
                    for bar in samples:
                        for view in (bar,bar[:,::-1],bar.astype(np.int16)):
                            channels=_fill_colour_channels(view,kind)
                            expected=paired_endpoint_fraction(*(_fill_profile_mask(channels,p) for p in FILL_PROFILES[kind][:2]))
                            reader=FillTrackReader(view,kind)
                            self.assertEqual(reader.endpoint(),expected)
                            self.assertEqual(reader.endpoint(),expected)

    def test_invalid_size_preserves_geometry_rejection(self):
        for h,w in ((4,155),(27,155),(10,64),(10,513)):
            reader=FillTrackReader(np.zeros((h,w,3),np.uint8),'hp')
            self.assertEqual(reader.endpoint(),(None,'geometry'))

    def test_diagnostics_still_export_all_profiles_on_weak_anchor(self):
        from vitals import fill_colour_evidence
        bar=np.zeros((10,155,3),np.uint8)
        reader=FillTrackReader(bar,'hp')
        self.assertEqual(reader.endpoint(),(None,'weak_anchor'))
        report=fill_colour_evidence(bar,'hp',_reader=reader)
        self.assertEqual(len(report['profiles']),3)
        self.assertEqual(report['paired_endpoint_comparison']['geometry_reason'],'weak_anchor')
        self.assertEqual(len(report['dark_colour_comparison']['profiles']),2)
