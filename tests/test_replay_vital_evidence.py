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

    def test_dark_geometry_is_separate_from_live_endpoint_and_counts_only_valid_observations(self):
        result=replay_report(self.report)
        self.assertEqual(result['counts'],{'compatible':1,'endpoint_abstained':1})
        missing,control=result['details']
        self.assertIsNone(missing['endpoint'])
        self.assertEqual([p['estimate'] for p in missing['dark_geometry_comparison']],[48/155]*2)
        self.assertTrue(all(p['status']=='compatible' for p in missing['dark_geometry_comparison']))
        self.assertEqual([p['estimate'] for p in control['dark_geometry_comparison']],[1.0]*2)
        self.assertTrue(all(p['near_full_incompatible'] for p in control['dark_geometry_comparison']))
        self.assertEqual(sum(r['count'] for r in result['dark_comparison_counts']),4)
        report=deepcopy(self.report)
        report['success_controls']['hp'][0]['fill_colour_comparison']['dark_colour_comparison']['profiles'][0]['row_counts'][0]+=1
        result=replay_report(report)
        self.assertEqual(result['counts']['invalid_observation'],1)
        self.assertEqual(sum(r['count'] for r in result['dark_comparison_counts']),2)
        self.assertTrue(all(r['cohort']=='missing' for r in result['dark_comparison_counts']))

    def test_first_live_dark_cohort_all_thirty_estimates_incompatible(self):
        import base64,zlib,hashlib
        from test_bundle_06351_1413_dark import META,DATA
        from replay_vital_evidence import dark_geometry_comparison
        raw=zlib.decompress(base64.b64decode(DATA,validate=True))
        self.assertEqual(hashlib.sha256(raw).hexdigest(),'c40308ecbf67a684d53451f45347d37eee71955537d6873dbfc9490036f5246c')
        results=[]
        for i,(cohort,kind,pair) in enumerate(META):
            masks=[np.unpackbits(np.frombuffer(raw[i*466+j:i*466+j+233],np.uint8),count=1860).reshape(12,155).astype(bool) for j in (0,233)]
            results.extend(dark_geometry_comparison(masks,pair))
        self.assertEqual(len(results),30)
        self.assertTrue(all(r['near_full_incompatible'] for r in results))
        empty=np.zeros((12,155),bool)
        self.assertEqual(dark_geometry_comparison([empty],(0,226))[0]['status'],'abstained')
        self.assertEqual(dark_geometry_comparison([empty],None)[0]['status'],'numeric_unavailable')

    def test_profile_geometry_audit_is_separate_from_established_endpoint(self):
        result=replay_report(self.report)
        missing,control=result['details']
        self.assertEqual(missing['status'],'endpoint_abstained')
        self.assertEqual(control['status'],'compatible')
        for row in (missing,control):
            audit=row['profile_geometry_audit']
            self.assertEqual([p['profile'] for p in audit['profiles']],['production','moderate','relaxed'])
            self.assertEqual(audit['profiles'][0]['estimate'],row['production'])
        self.assertEqual(missing['profile_geometry_audit']['profiles'][0]['anchor_rows'],0)
        self.assertEqual(missing['profile_geometry_audit']['weaker_pair']['reason'],'weak_anchor')

    def test_band_audit_handles_blank_and_full_controls_without_inventing_endpoint(self):
        from replay_vital_evidence import profile_geometry_audit
        blank=np.zeros((10,155),bool)
        full=np.ones_like(blank)
        audit=profile_geometry_audit([blank,blank,blank],None)['band_observation']
        self.assertTrue(audit['production_empty'])
        self.assertEqual(audit['moderate_nonempty_rows'],0)
        self.assertIsNone(audit['moderate_last_column_exclusive'])
        self.assertIsNone(audit['relaxed_pixels_after_moderate_end'])
        audit=profile_geometry_audit([full,full,full],(100,100))['band_observation']
        self.assertFalse(audit['production_empty'])
        self.assertEqual(audit['moderate_nonempty_rows'],10)
        self.assertEqual(audit['moderate_last_column_exclusive'],155)
        self.assertEqual(audit['relaxed_pixels_after_moderate_end'],0)
