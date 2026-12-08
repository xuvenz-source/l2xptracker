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
