"""Final diagnostic evidence, exact masks and duplicate-aware comparisons."""
import unittest
import numpy as np
from bundle_06345_1633_replay import loot_cases,adena_masks,run_final_bundle
from snapshot_06345_1621_loot_replay import cases
from bundle_06344_1339_replay import reward_row
from paired_glyphs import _paired_packed
from expanded_reward_shadow import _shadow_word
from chat_native import colour_mask

class FinalBundleReplayTests(unittest.TestCase):
    def test_new_suffix_source_labels_and_previous_pair_exclusion(self):
        cohort=list(loot_cases())
        self.assertEqual([(n,p,label) for n,p,label,_,_ in cohort],[
            (5,'adena',(3,'Iron Ore.')),(6,'item',(72,'Wooden Arrow.')),
            (7,'adena',(3,'Iron Ore.')),(8,'item',(26,'Wooden Arrow.')),
            (9,'adena',(4,'Silver Nugget.')),(10,'adena',(113,'Wooden Arrow.')),
            (11,'adena',(68,'Wooden Arrow.'))])
        def keys(rows):
            return {(p,a.shape,a.tobytes(),b.tobytes()) for _,p,_,a,b in rows}
        self.assertFalse(keys(cohort)&keys(cases()))

    def test_58_mask_roundtrip(self):
        a,b=adena_masks()
        row=reward_row('adena',a,b)
        for t,mask in ((180,a),(195,b)):
            np.testing.assert_array_equal(colour_mask(row,'adena',t)[4:-4,4:-4],mask)

    def test_comparison_denominators_and_no_wrong_reward(self):
        report=run_final_bundle()
        self.assertEqual(report['loot']['source_rows'],7)
        for name in ('baseline','expanded'):
            result=report['loot'][name]
            self.assertEqual(sum(result['outcomes'].values()),7)
            self.assertEqual(sum(result['amount_outcomes'].values()),7)
        for result in report['adena58'].values():
            self.assertIn(result['outcome'],('correct','abstain'))
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(_shadow_word.cache_info().currsize,0)
        self.assertEqual(run_final_bundle(),report)

    def test_structural_controls_for_both_held_out_cohorts(self):
        from snapshot_06345_1621_loot_replay import run_snapshot_loot
        for report,size in ((run_snapshot_loot(),5),(run_final_bundle()['loot'],7)):
            for mode in ('baseline','expanded_strict','expanded'):
                controls=report[mode]['synthetic_controls']
                self.assertEqual(controls['cases'],4*size)
                self.assertEqual(controls['false_accepts'],[])
                self.assertEqual(controls['by_variant'],{name:{'correct_reject':size} for name in ('blank_boundary','non_nested','quantity_only','excess_word_gap')})

    def test_expansion_and_contextual_effects_have_separate_denominators(self):
        from snapshot_06345_1621_loot_replay import run_snapshot_loot
        for report,size in ((run_snapshot_loot(),5),(run_final_bundle()['loot'],7)):
            for mode in ('baseline','expanded_strict','expanded'):
                result=report[mode]
                self.assertEqual(sum(result['outcomes'].values()),size)
                self.assertEqual(sum(result['amount_outcomes'].values()),size)
            for stage in ('index_expansion','contextual_agreement'):
                for field in ('outcome','amount_outcome'):
                    self.assertEqual(sum(report['transitions'][stage][field].values()),size)
            # Independent spelling may affect names, never the numeric token.
            strict=report['expanded_strict']['details']
            contextual=report['expanded']['details']
            self.assertEqual([r['amount_token'] for r in strict],[r['amount_token'] for r in contextual])
            self.assertTrue(all(a==b for a,b in (k.split('->') for k in report['transitions']['contextual_agreement']['amount_outcome'])))
