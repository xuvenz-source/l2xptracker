"""The release gate checks actual retained evidence, not just report totals."""
import unittest
from copy import deepcopy
from evidence_release_gate import run_gate,verify_reward_report,verify_loot_report
from bundle_06345_1536_replay import run_bundle_1536
from snapshot_06345_1621_loot_replay import run_snapshot_loot


class EvidenceReleaseGateTests(unittest.TestCase):
    def test_recorded_evidence_release_gate(self):
        result=run_gate()
        self.assertGreaterEqual(result['rewards']['expanded']['correct'],17)
        self.assertEqual(result['rewards']['expanded']['numeric_exact'],23)
        self.assertEqual(result['snapshot_loot']['expanded']['controls'],20)
        self.assertEqual(result['final_loot']['expanded']['controls'],28)
        self.assertEqual(sum(sum(c.values()) for c in result['vitals'].values()),21)
        release=result['release_06347']
        self.assertEqual(release['xp_rows'],6)
        self.assertGreaterEqual(release['xp_direct'],4)
        self.assertEqual(release['earlier_yellow_rows'],15)
        self.assertEqual(release['earlier_yellow_recoveries'],1)
        self.assertEqual(release['new_yellow_rows'],8)
        self.assertEqual(release['new_yellow_recoveries'],0)
        self.assertEqual(release['vital_pairs'],3)
        self.assertEqual(release['vital_observations'],12)
        current=result['release_06348']
        self.assertEqual(current['xp_rows'],10)
        self.assertEqual(current['xp_distinct'],9)
        self.assertGreaterEqual(current['xp_direct'],9)
        self.assertGreaterEqual(current['xp_recovered_partials'],5)
        self.assertEqual(current['xp_controls'],40)
        self.assertEqual(current['vital_cases'],15)
        self.assertEqual(current['vital_profile_agreement'],[0,9,9])
        latest=result['release_06349']
        self.assertEqual(latest['xp_rows'],11)
        self.assertEqual(latest['xp_distinct'],10)
        self.assertGreaterEqual(latest['xp_direct'],9)
        self.assertGreaterEqual(latest['xp_recovered_partials'],5)
        self.assertEqual(latest['xp_controls'],44)
        self.assertEqual(latest['native_chat_controls'],10)
        self.assertEqual(latest['vital_successes'],8)
        self.assertEqual(latest['vital_misses'],11)
        snapshot=result['snapshot_1538']
        self.assertEqual(snapshot['rows'],11)
        self.assertGreaterEqual(snapshot['outcomes']['shot_accepted'],5)
        self.assertEqual(sum(snapshot['outcomes'].values()),11)
        final=result['final_1609']
        self.assertEqual(final['rows'],28)
        self.assertEqual(final['outcomes']['adena_accepted'],12)
        self.assertGreaterEqual(final['outcomes']['shot_accepted'],9)
        self.assertEqual(final['outcomes']['native_without_ocr'],12)

    def test_gate_fails_on_wrong_reward_even_if_report_counters_unchanged(self):
        report=run_bundle_1536()
        row=next(r for r in report['expanded']['details'] if r['expected'] is not None)
        row['candidate']=(999999,)
        with self.assertRaisesRegex(AssertionError,'wrong reward'):verify_reward_report(report)

    def test_gate_fails_on_lost_expanded_numeric_coverage(self):
        report=run_bundle_1536()
        row=next(r for r in report['expanded']['details'] if r['number_tokens'])
        row['number_tokens'][0]['candidate']=None
        with self.assertRaisesRegex(AssertionError,'numeric coverage'):verify_reward_report(report)

    def test_gate_fails_on_contextual_quantity_change_and_false_accept(self):
        report=run_snapshot_loot()
        changed=deepcopy(report)
        row=next(r for r in changed['expanded']['details'] if r['amount_token'] is not None)
        row['amount_token']=None
        with self.assertRaisesRegex(AssertionError,'changed strict numeric'):verify_loot_report(changed,5)
        changed=deepcopy(report)
        changed['expanded']['synthetic_controls']['false_accepts']=[dict(row=1,candidate=(82,'Wooden Arrow.'))]
        with self.assertRaisesRegex(AssertionError,'suffix false accept'):verify_loot_report(changed,5)

    def test_final_chat_gate_rejects_wrong_events_and_lost_native_controls(self):
        from evidence_release_gate import verify_final_chat_outcomes
        from bundle_06348_1609_chat import cases
        # Construct a valid report from reference transcripts, then inject
        # failures without changing the cohort size or accepted outcome.
        records=[(source,kind,line,reads,'line' if reads else 'template_line',line,2 if reads else 0)
                 for source,kind,line,row,reads in cases()]
        self.assertEqual(verify_final_chat_outcomes(records)['rows'],28)
        wrong=list(records)
        first=wrong[0]
        wrong[0]=(*first[:5],'Use Soulshot: No Grade.',first[6])
        with self.assertRaisesRegex(AssertionError,'wrong accepted event'):
            verify_final_chat_outcomes(wrong)
        wrong=list(records)
        i=next(i for i,r in enumerate(wrong) if not r[3])
        wrong[i]=(*wrong[i][:6],1)
        with self.assertRaisesRegex(AssertionError,'native control invoked OCR'):
            verify_final_chat_outcomes(wrong)
