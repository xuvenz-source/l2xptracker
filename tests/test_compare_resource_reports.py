import unittest
from compare_resource_reports import compare,summarize

def sample(ms,cpu,*,state='tracking',capture='SESSION ACTIVE',calls=0,spike=False,hud=True):
    return dict(interval_ms=ms,cpu_core_pct=cpu,interval_state=state,capture_state=capture,
                hud_enabled=hud,globes_configured=True,ocr_completed=[calls],cpu_spike=spike)

def report(rows,threshold=30):
    return dict(schema=1,version='test',logical_cpus=32,samples=rows,
                interval_target_ms=500,spike_threshold_core_pct=threshold,
                ocr_activity_columns=['chat_ocr_call'])

class CompareResourceTests(unittest.TestCase):
    def test_weighted_comparison_and_missing_activity(self):
        before=report([sample(500,10,calls=1),sample(1000,40,calls=None,spike=True),
                       sample(500,2,state='paused')])
        after=report([sample(500,20),sample(1000,20),sample(500,4,state='tracking',capture='CHAT HIDDEN')])
        r=compare(before,after)
        matched=next(x for x in r['groups'] if x['capture_state']=='SESSION ACTIVE' and x['state']=='tracking')
        self.assertEqual(matched['before']['average_core_pct'],30)
        self.assertEqual(matched['average_core_pct_delta'],-10)
        self.assertEqual(matched['spike_share_pp_delta'],-50)
        self.assertEqual(matched['before']['activity']['chat_ocr_call'],
                         dict(calls=1,known_seconds=.5,missing_samples=1))
        self.assertTrue(all(x['average_core_pct_delta'] is None for x in r['groups'] if x is not matched))

    def test_mixed_states_and_invalid_intervals_excluded(self):
        r=summarize(report([sample(500,5,state='mixed'),sample(0,1),sample(500,float('nan')),sample(500,9)]))
        self.assertEqual(r['excluded_samples'],3)
        self.assertEqual(len(r['groups']),1)

    def test_different_spike_policies_suppress_spike_delta(self):
        r=compare(report([sample(500,40,spike=True)]),report([sample(500,20)],threshold=50))
        self.assertFalse(r['same_spike_policy'])
        self.assertIsNone(r['groups'][0]['spike_share_pp_delta'])
        self.assertEqual(r['groups'][0]['average_core_pct_delta'],-20)

    def test_hud_state_not_combined_and_bad_schema_rejected(self):
        r=compare(report([sample(500,10)]),report([sample(500,10,hud=False)]))
        self.assertEqual(len(r['groups']),2)
        self.assertTrue(all(x['average_core_pct_delta'] is None for x in r['groups']))
        with self.assertRaises(ValueError):summarize(dict(schema=True))

    def test_real_monitor_idle_and_draining_null_capture_with_missing_readings(self):
        from resource_monitor import ResourceMonitor
        from performance_stats import PerformanceStats
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        context=dict(state='idle',capture_state=None,hud_enabled=False,globes_configured=False,queue_batches=0)
        monitor.poll(stats,context,wall=0,cpu=0,memory=lambda:None,gui=lambda:(None,None))
        monitor.poll(stats,context,wall=.5,cpu=.01,memory=lambda:100,gui=lambda:(None,None))
        monitor.poll(stats,context,wall=2,cpu=.02,memory=lambda:None,gui=lambda:(None,None))
        draining=dict(context,state='draining',queue_batches=2)
        monitor.poll(stats,draining,wall=2.5,cpu=.03,memory=lambda:200,gui=lambda:(None,None))
        monitor.poll(stats,draining,wall=3,cpu=.04,memory=lambda:300,gui=lambda:(None,None))
        result=summarize(monitor.report())
        self.assertEqual(result['excluded_samples'],1)
        idle=result['groups'][('idle','NOT RUNNING',False,False)]
        self.assertEqual((idle['samples'],idle['ram_known_samples'],idle['ram_median_bytes']), (2,1,100))
        self.assertEqual((idle['delayed_samples'],idle['delay_known_samples']),(1,2))
        drain=result['groups'][('draining','NOT RUNNING',False,False)]
        self.assertEqual((drain['queue_peak'],drain['queue_nonempty_samples']),(2,1))
        self.assertTrue(compare(monitor.report(),monitor.report())['same_logical_cpu_count'])

    def test_known_context_changes_excluded_and_legacy_unknown_remains_visible(self):
        from resource_monitor import ResourceMonitor
        from performance_stats import PerformanceStats
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        context=dict(state='tracking',capture_state='SESSION ACTIVE',hud_enabled=True,globes_configured=True)
        for wall,cpu,hud,capture in ((0,0,True,'SESSION ACTIVE'),(.5,.01,True,'SESSION ACTIVE'),
                (1,.02,False,'SESSION ACTIVE'),(1.5,.03,False,'SESSION ACTIVE'),
                (2,.04,False,'CHAT HIDDEN'),(2.5,.05,False,'CHAT HIDDEN')):
            monitor.poll(stats,dict(context,hud_enabled=hud,capture_state=capture),wall=wall,cpu=cpu,
                         memory=lambda:None,gui=lambda:(None,None))
        r=monitor.report()
        self.assertEqual([x['context_stable'] for x in r['samples']],[True,False,True,False,True])
        summary=summarize(r)
        self.assertEqual(summary['excluded_context_changes'],2)
        self.assertEqual(summary['excluded_samples'],2)
        self.assertEqual(sum(v['matching_context_endpoints'] for v in summary['groups'].values()),3)
        for row in r['samples']:row.pop('context_stable')
        old=summarize(r)
        self.assertEqual(old['excluded_context_changes'],0)
        self.assertEqual(sum(v['unknown_context_endpoints'] for v in old['groups'].values()),5)

    def test_context_baseline_resets_after_monitor_disabled(self):
        from resource_monitor import ResourceMonitor
        from performance_stats import PerformanceStats
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        context=dict(state='tracking',capture_state='SESSION ACTIVE',hud_enabled=True,globes_configured=True)
        monitor.poll(stats,context,wall=0,cpu=0)
        monitor.enable(False);monitor.enable(True)
        self.assertIsNone(monitor.poll(stats,dict(context,hud_enabled=False),wall=2,cpu=.1))
        row=monitor.poll(stats,dict(context,hud_enabled=False),wall=3,cpu=.2)
        self.assertIs(row['context_stable'],True)

    def test_full_bundle_resource_member_matches_standalone_report(self):
        import tempfile,json,zipfile
        from pathlib import Path
        from compare_resource_reports import load_report
        from diagnostic_bundle import export_bundle
        from resource_monitor import ResourceMonitor
        from performance_stats import PerformanceStats
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        context=dict(state='tracking',capture_state='SESSION ACTIVE',hud_enabled=True,globes_configured=True)
        monitor.poll(stats,context,wall=0,cpu=0)
        monitor.poll(stats,context,wall=1,cpu=.1)
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            path=root/'resource.json';monitor.save(path)
            bundle,_=export_bundle(root,None,monitor,{}, {})
            self.assertEqual(load_report(path),load_report(bundle))
            self.assertEqual(compare(load_report(path),load_report(bundle))['groups'][0]['average_core_pct_delta'],0)
            missing=root/'missing.zip'
            with zipfile.ZipFile(missing,'w') as archive:archive.writestr('elsewhere/resource.json','{}')
            with self.assertRaises(ValueError):load_report(missing)

    def test_duplicate_bundle_members_and_oversized_member_rejected(self):
        import tempfile,zipfile,warnings
        from pathlib import Path
        from unittest.mock import patch
        from compare_resource_reports import load_report,RESOURCE_MEMBER
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'duplicate.zip'
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',UserWarning)
                with zipfile.ZipFile(path,'w') as archive:
                    archive.writestr(RESOURCE_MEMBER,'{}')
                    archive.writestr(RESOURCE_MEMBER,'{}')
            with self.assertRaises(ValueError):load_report(path)
            with zipfile.ZipFile(path,'w') as archive:archive.writestr(RESOURCE_MEMBER,' '*1024)
            with patch('compare_resource_reports.MAX_REPORT_BYTES',100):
                with self.assertRaises(ValueError):load_report(path)

    def test_recent_resource_snapshot_comparison_preserves_sampling_policy(self):
        from datetime import datetime,timedelta,timezone
        from evidence_snapshot import recent_resources
        from resource_monitor import ResourceMonitor
        from performance_stats import PerformanceStats
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        now=datetime(2026,12,8,12,0,tzinfo=timezone.utc)
        context=dict(state='tracking',capture_state='SESSION ACTIVE',hud_enabled=True,globes_configured=True)
        monitor.poll(stats,context,wall=0,cpu=0)
        monitor.poll(stats,context,wall=1,cpu=.4,stamp=now.isoformat())
        recent=recent_resources(monitor,now-timedelta(minutes=5),now)
        comparison=compare(monitor.report(),recent)
        self.assertTrue(comparison['same_spike_policy'])
        self.assertEqual(comparison['groups'][0]['average_core_pct_delta'],0)
        self.assertEqual(comparison['groups'][0]['spike_share_pp_delta'],0)

    def test_legacy_recent_snapshot_allows_cpu_but_not_spike_rate_comparison(self):
        old=report([sample(500,40,spike=True)])
        old.update(window_start='2026-12-08T11:55:00+00:00',window_end='2026-12-08T12:00:00+00:00')
        old.pop('spike_threshold_core_pct')
        new=report([sample(500,20)])
        result=compare(old,new)
        self.assertFalse(result['same_spike_policy'])
        self.assertEqual(result['groups'][0]['average_core_pct_delta'],-20)
        self.assertIsNone(result['groups'][0]['spike_share_pp_delta'])
        self.assertIsNone(result['before']['spike_threshold_core_pct'])
        self.assertFalse(compare(old,old)['same_spike_policy'])
        with self.assertRaises(ValueError):summarize(dict(old,spike_threshold_core_pct=None))
        old.pop('window_start')
        with self.assertRaises(ValueError):summarize(old)
