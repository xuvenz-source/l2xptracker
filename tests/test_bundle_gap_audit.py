"""Fresh-cohort gap diagnostics cannot create new candidates or training data."""
import unittest
from bundle_gap_audit import reference_tokens,run_fresh_gap_audit
from paired_glyphs import _paired_packed

class FreshBundleGapAuditTests(unittest.TestCase):
    def test_reference_does_not_guess_unlabelled_adena_verb(self):
        self.assertNotIn(2,reference_tokens('adena',(126,)))
        self.assertEqual(reference_tokens('xp',(235,8))[6],'8')
        self.assertEqual(reference_tokens('item','Animal Bone.'),{0:'Animal',1:'Bone.'})

    def test_fresh_cohort_unresolved_tokens_and_strict_numbers(self):
        report=run_fresh_gap_audit()
        self.assertEqual(report['numeric_outcomes'],{'correct':17,'abstain':2})
        self.assertEqual(report['unresolved_tokens'],9)
        self.assertEqual({r['row'] for r in report['details']},{3,7,9,13,14,16,17,20})
        self.assertEqual({(r['row'],r['expected']) for r in report['details'] if r['role']=='number'},
                         {(3,'8'),(17,'126')})
        self.assertTrue(all(r['candidate'] is None for r in report['details']))
        self.assertEqual(report['token_outcomes']['unlabelled'],9)
        self.assertEqual(report['skipped'],[])
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(run_fresh_gap_audit(),report)

    def test_followup_audit_keeps_only_unverified_sp_token(self):
        report=run_fresh_gap_audit(followup=True)
        self.assertEqual(report['numeric_outcomes'],{'correct':18,'abstain':1})
        self.assertEqual(report['unresolved_tokens'],1)
        detail=report['details'][0]
        self.assertEqual((detail['row'],detail['role'],detail['expected']),(3,'number','8'))
        self.assertIsNone(detail['candidate'])
        for threshold in ('low','high'):
            span=detail['audit'][threshold]
            self.assertEqual(span['status'],'unverified_single_token')
            self.assertEqual(span['start'],0)
            self.assertGreater(span['stop'],0)
        self.assertEqual(report['skipped'],[])
        self.assertEqual(_paired_packed.cache_info().currsize,0)
