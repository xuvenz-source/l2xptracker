import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from audit_consumable_bundle import analyze_bundle,summarize_report
from consumable_flow_audit import ConsumableFlowAudit
from consumable_transition_trace import ConsumableTransitionTrace


class ConsumableBundleAuditTests(unittest.TestCase):
    def test_current_empty_reports_are_observed_zero_not_unknown(self):
        data=summarize_report(dict(consumable_flow=ConsumableFlowAudit().report(),
                                   consumable_transition_trace=ConsumableTransitionTrace().report()))
        self.assertEqual(data['flow']['observed_accepted'],0)
        self.assertEqual(data['flow']['observed_decisions'],0)
        self.assertIsNone(data['flow']['max_interval_ms'])
        self.assertEqual(data['trace']['eligibility_probes']['attempted'],0)

    def test_legacy_missing_sections_and_counters_are_unknown(self):
        self.assertIsNone(summarize_report({})['flow'])
        flow=ConsumableFlowAudit().report();flow['schema']=2
        flow.pop('continuity_exclusions')
        trace=ConsumableTransitionTrace().report();trace['schema']=2
        trace.pop('eligibility_probes')
        data=summarize_report(dict(consumable_flow=flow,consumable_transition_trace=trace))
        self.assertIsNone(data['flow']['continuity_exclusions']['baseline'])
        self.assertIsNone(data['trace']['eligibility_probes']['attempted'])

    def test_edge_summary_preserves_ties_and_separates_observation_counts(self):
        trace=ConsumableTransitionTrace().report()
        trace['counts']['no_overlap']=10
        trace['samples']['no_overlap']=[
            dict(new_ids=[1,2,3,4],candidates=[dict(shift=0,score=.5),dict(shift=1,score=.5)],
                 left_edge_probe=dict(candidates=[dict(shift=0,score=.5),dict(shift=1,score=.8)])),
            dict(new_ids=[1,2,3,4],candidates=[dict(shift=0,score=.5)],
                 left_edge_probe=dict(candidates=[dict(shift=0,score=.8),dict(shift=1,score=.8)])),
            dict(new_ids=[1,2,3,4],candidates=[])]
        r=summarize_report(dict(consumable_transition_trace=trace))['trace']['reasons']['no_overlap']
        self.assertEqual(r,dict(observed=10,retained=3,edge_probes=2,
                                best_shift_set_changed=2,different_unique_positive_best=1))

    def test_inconsistent_totals_and_noninteger_counts_rejected(self):
        flow=ConsumableFlowAudit().report()
        flow['recognition_decisions']=1
        with self.assertRaises(ValueError):summarize_report(dict(consumable_flow=flow))
        flow['recognition_decisions']=0;flow['outcomes']['review']=True
        with self.assertRaises(ValueError):summarize_report(dict(consumable_flow=flow))

    def test_invalid_candidate_scores_rejected(self):
        trace=ConsumableTransitionTrace().report()
        trace['counts']['changed_zero']=1
        trace['samples']['changed_zero']=[dict(new_ids=[1,2,3,4],
            candidates=[dict(shift=1,score=float('nan'))])]
        with self.assertRaises(ValueError):summarize_report(dict(consumable_transition_trace=trace))

    def test_full_bundle_read_binds_digest_and_omits_private_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'evidence.zip'
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('l2-tahoma-diagnostics.json',json.dumps(
                    dict(consumable_flow=ConsumableFlowAudit().report(),private='name')))
                z.writestr('row-01/raw.png',b'ignored')
            result=analyze_bundle(path)
            self.assertEqual(len(result['sha256']),64)
            self.assertNotIn('private',result)
            self.assertNotIn('name',json.dumps(result))

    def test_duplicate_member_and_invalid_json_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'evidence.zip'
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('l2-tahoma-diagnostics.json','{"x":1,"x":2}')
            with self.assertRaises(ValueError):analyze_bundle(path)
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',UserWarning)
                with zipfile.ZipFile(path,'a') as z:
                    z.writestr('l2-tahoma-diagnostics.json','{}')
            with self.assertRaises(ValueError):analyze_bundle(path)


if __name__=='__main__':unittest.main()
