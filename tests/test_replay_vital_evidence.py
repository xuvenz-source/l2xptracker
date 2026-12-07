"""Offline archive audit with actual native digits and controlled fill geometry."""
import json,tempfile,unittest,zipfile
from copy import deepcopy
from pathlib import Path
import numpy as np
from test_vital_digits import sample
from vital_monitor import VitalMonitor
from vitals import bar_fraction
from replay_vital_evidence import replay_report,replay_archive

class VitalArchiveReplayTests(unittest.TestCase):
    def setUp(self):
        m=VitalMonitor()
        pair,_,digits=sample(2)
        gray=digits[:,:,0].copy()
        bar=np.zeros((12,155,3),np.uint8)
        bar[:,:138]=(180,0,0);bar[:,138:]=(42,0,0)
        fraction=bar_fraction(bar,'hp')
        m.record_fill_control('hp',bar,pair,fraction,gray.shape,gray.tobytes(),1)
        pair,_,digits=sample(3)
        bar=np.zeros((12,155,3),np.uint8);bar[:,:48]=(0,0,42)
        m.fraction_for('mp',bar)
        m.record_missing_fill('mp',bar,numeric_bar=digits)
        self.report=m.native_miss_report()

    def test_full_and_recent_replay_do_not_count_latest_aliases(self):
        full=replay_report(self.report)
        self.assertEqual(full['observations'],2)
        self.assertEqual(full['counts'],{'compatible':1,'endpoint_abstained':1})
        self.assertEqual(full['distinct_paired_mask_claims'],2)
        self.assertEqual(full['numeric_replay_counts'],{'same':2})
        self.assertTrue(all(r['dark_profiles'] for r in full['details']))
        recent={'missing_fill':self.report['missing_fill_history'],
                'success_controls':self.report['success_controls']}
        self.assertEqual(replay_report(recent,recent=True),full)
        with tempfile.TemporaryDirectory() as tmp:
            for name,data in (('l2-tahoma-diagnostics.json',{'vital_native_misses':self.report}),
                              ('l2-vital-evidence.json',recent)):
                path=Path(tmp)/'bundle.zip'
                with zipfile.ZipFile(path,'w') as archive:archive.writestr(name,json.dumps(data))
                self.assertEqual(replay_archive(path),full)
        serialized=json.dumps(full)
        for private in ('packed_hex','decoded_pair','row_counts','column_counts'):
            self.assertNotIn(private,serialized)

    def test_duplicate_claims_and_corrupt_masks_are_not_counted_as_valid_distinct(self):
        report=deepcopy(self.report)
        missing=report['missing_fill_history']['mp']
        missing.append(deepcopy(missing[0]))
        result=replay_report(report)
        self.assertEqual(result['observations'],3)
        self.assertEqual(result['distinct_paired_mask_claims'],2)
        self.assertTrue(result['details'][1]['duplicate'])
        for variant in ('padding','occupancy','profile','endpoint','numeric'):
            report=deepcopy(self.report)
            row=report['missing_fill_history']['mp'][0]
            if variant=='padding':
                p=row['profiles'][0];p['packed_hex']=p['packed_hex'][:-1]+'1'
            elif variant=='occupancy':
                row['dark_colour_comparison']['profiles'][0]['row_counts'][0]+=1
            elif variant=='profile':
                row['profiles'][0]['channel_min_exclusive']+=1
            elif variant=='endpoint':
                row['paired_endpoint_comparison']['candidate_fraction']=.5
            else:
                row['numeric_comparison']['thresholds'][0]['decoded_pair']=[100,1]
            with self.subTest(variant=variant):
                result=replay_report(report)
                self.assertEqual(result['counts']['invalid_observation'],1)
                self.assertEqual(result['distinct_paired_mask_claims'],1)

    def test_legacy_latest_alias_and_absent_dark_profiles_remain_replayable(self):
        report=deepcopy(self.report)
        report.pop('missing_fill_history')
        report['missing_fill']['mp'].pop('dark_colour_comparison')
        report['missing_fill']['mp'].pop('paired_endpoint_comparison')
        result=replay_report(report)
        self.assertEqual(result['observations'],2)
        self.assertEqual(result['counts'],{'compatible':1,'endpoint_abstained':1})
        self.assertFalse(result['details'][0]['dark_profiles'])

    def test_recorded_digit_claim_drift_is_separate_from_fill_compatibility(self):
        report=deepcopy(self.report)
        row=report['success_controls']['hp'][0]
        # Same compatible ratio but a different exact numeric value.
        row['pair']=[450,505]
        for p in row['numeric_comparison']['thresholds']:p['decoded_pair']=[450,505]
        result=replay_report(report)
        self.assertEqual(result['counts'],{'compatible':1,'endpoint_abstained':1})
        self.assertEqual(result['numeric_replay_counts'],{'same':1,'changed':1})
        self.assertTrue(result['details'][1]['current_native_endpoint_compatible'])
        self.assertEqual(result['details'][1]['numeric_replay'],'changed')
