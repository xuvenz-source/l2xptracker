"""Bounded memory and delay evidence survives ordinary sample eviction."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from resource_monitor import ResourceMonitor,RAM_JUMP_BYTES
from performance_stats import PerformanceStats

class ResourceEventTests(unittest.TestCase):
    def test_memory_growth_and_delay_without_cpu_spike(self):
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:100)
        monitor.poll(stats,{},wall=.5,cpu=.025,memory=lambda:100,stamp='first')
        stats.record('resource_export',.3,cpu=.04)
        monitor.poll(stats,{},wall=2,cpu=.05,memory=lambda:100+RAM_JUMP_BYTES,stamp='event')
        report=monitor.report()
        self.assertEqual(report['spikes_total'],0)
        self.assertEqual(report['delayed_samples'],1)
        self.assertEqual(report['observed_seconds'],2)
        self.assertEqual(report['longest_interval_sample']['at'],'event')
        self.assertEqual(report['peak_ram_sample']['at'],'event')
        self.assertEqual(report['recent_delays'][0]['top_operations'][0]['operation'],'resource_export')
        self.assertEqual(report['recent_ram_jumps'][0]['ram_delta_bytes'],RAM_JUMP_BYTES)
        self.assertEqual(report['ram_jumps_total'],1)

    def test_unknown_reading_disable_and_clock_reset_break_comparison(self):
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        def tick(w,c,r):monitor.poll(stats,{},wall=w,cpu=c,memory=lambda:r)
        tick(0,0,0);tick(.5,.01,100);tick(1,.02,None);tick(1.5,.03,2*RAM_JUMP_BYTES)
        monitor.enable(False);monitor.enable(True)
        tick(2,.04,0);tick(2.5,.05,4*RAM_JUMP_BYTES)
        tick(3,.01,100);tick(3.5,.02,6*RAM_JUMP_BYTES)
        self.assertEqual(monitor.ram_jump_count,0)
        tick(4,.03,7*RAM_JUMP_BYTES)
        self.assertEqual(monitor.ram_jump_count,1)
        self.assertEqual(monitor.report()['peak_ram_bytes'],7*RAM_JUMP_BYTES)

    def test_bounded_event_history_and_lifetime_extrema_roundtrip(self):
        with patch('resource_monitor.LIMIT',2),patch('resource_monitor.DELAY_LIMIT',2),patch('resource_monitor.RAM_JUMP_LIMIT',2):
            monitor=ResourceMonitor(True)
        stats=PerformanceStats();wall=cpu=0
        monitor.poll(stats,{},wall=wall,cpu=cpu,memory=lambda:0)
        for i in range(1,8):
            wall+=3 if i==1 else 1.5
            cpu+=.01
            monitor.poll(stats,{},wall=wall,cpu=cpu,memory=lambda:i*RAM_JUMP_BYTES,stamp=str(i))
        report=monitor.report()
        self.assertEqual(report['retained_samples'],2)
        self.assertEqual(report['delayed_samples'],7)
        self.assertEqual(report['ram_jumps_total'],6)
        self.assertEqual([x['at'] for x in report['recent_delays']],['6','7'])
        self.assertEqual([x['at'] for x in report['recent_ram_jumps']],['6','7'])
        self.assertEqual(report['longest_interval_sample']['at'],'1')
        self.assertEqual(report['peak_ram_sample']['at'],'7')
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'resource.json';monitor.save(path)
            self.assertEqual(json.loads(path.read_text()),report)
        monitor.reset()
        self.assertEqual(monitor.report()['recent_ram_jumps'],[])
        self.assertIsNone(monitor.report()['longest_interval_sample'])

    def test_sampling_uses_only_one_memory_read_per_valid_interval(self):
        monitor=ResourceMonitor(True);stats=PerformanceStats();mem=Mock(return_value=100)
        monitor.poll(stats,{},wall=0,cpu=0,memory=mem)
        monitor.poll(stats,{},wall=.1,cpu=.001,memory=mem)
        monitor.poll(stats,{},wall=.5,cpu=.01,memory=mem)
        monitor.poll(stats,{},wall=1,cpu=.02,memory=mem)
        self.assertEqual(mem.call_count,2)
