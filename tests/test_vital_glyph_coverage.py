import json,unittest
from unittest.mock import patch
import numpy as np
from vital_glyph_coverage import VitalGlyphCoverage
from test_06357_target_vital_pairs import hp
from test_vital_digits import sample
from test_replay_vital_evidence import VitalArchiveReplayTests
from replay_vital_evidence import replay_report


class VitalGlyphCoverageTests(unittest.TestCase):
    def test_retained_hp_witness_is_not_transferred_to_mp(self):
        lo,hi=hp();c=VitalGlyphCoverage()
        c.inspect(lo,hi,'hp',sample_id=1)
        c.inspect(lo,hi,'mp',sample_id=2)
        p=c.summary()['profiles']
        self.assertEqual(p['hp']['reasons'],{'observed_pair':1})
        self.assertEqual(p['hp']['review_queue']['total'],0)
        self.assertEqual(p['mp']['reasons'],{'single_threshold':1})
        self.assertGreater(p['mp']['review_queue']['total'],0)

    def test_verified_controls_and_edge_rejection(self):
        c=VitalGlyphCoverage()
        for i in range(6):
            _,_,rgb=sample(i);gray=rgb[:,:,0]
            c.inspect(gray>=140,gray>=175,'hp')
            c.inspect(gray>=140,gray>=175,'mp')
        lo,hi=hp();hi[0,0]=True
        c.inspect(lo,hi,'mp')
        lo[0,0]=True
        c.inspect(lo,hi,'mp')
        p=c.summary()['profiles']
        self.assertEqual(p['hp']['reasons'],{'baseline':6})
        self.assertEqual(p['mp']['reasons'],{'baseline':6,'non_nested':1,'edge_pixels':1})
        self.assertEqual(p['mp']['review_queue']['total'],0)

    def test_repeat_and_profile_isolation(self):
        lo,hi=hp()
        c=VitalGlyphCoverage()
        with patch('vital_glyph_coverage.compare',return_value={'reason':'pair_unverified'}):
            for kind in ('hp','mp','mp'):
                c.inspect(lo,hi,kind,sample_id=4)
        p=c.summary()['profiles']
        a=p['hp']['review_queue']['entries'];b=p['mp']['review_queue']['entries']
        self.assertTrue(a and b)
        self.assertFalse({r['id'] for r in a}&{r['id'] for r in b})
        self.assertTrue(all(r['samples']==2 and r['distinct_failed_word_shapes']==1 for r in b))
        self.assertNotIn('packed_hex',json.dumps(p))
        self.assertNotIn('candidate',json.dumps(p))

    def test_archive_replay_opt_in_preserves_existing_report(self):
        control=VitalArchiveReplayTests()
        control.setUp()
        baseline=replay_report(control.report)
        result=replay_report(control.report,glyph_coverage=True)
        p=result.pop('vital_glyph_review')['profiles']
        self.assertEqual(result,baseline)
        self.assertEqual(p['hp']['samples'],1)
        self.assertEqual(p['mp']['samples'],1)
