import json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from resource_monitor import ResourceMonitor
from performance_stats import PerformanceStats
from diagnostic_ui import DiagnosticActions
from status_strip import StatusStrip

class ResourceMonitorTests(unittest.TestCase):
    def test_cpu_spike_and_operation_deltas(self):
        monitor=ResourceMonitor(True);monitor.logical_cpus=8
        stats=PerformanceStats();memory=Mock(return_value=128*1048576)
        context=dict(state='tracking',hud_enabled=True,globes_configured=True,queue_batches=1)
        self.assertIsNone(monitor.poll(stats,context,wall=10,cpu=1,memory=memory))
        self.assertIsNone(monitor.poll(stats,context,wall=10.25,cpu=1.1,memory=memory))
        memory.assert_not_called()
        stats.record('chat_row_masks',.3,cpu=.2)
        stats.record('hud_globe_render',.05,cpu=.03)
        sample=monitor.poll(stats,context,wall=10.5,cpu=1.25,memory=memory,stamp='sample')
        self.assertEqual(sample['cpu_core_pct'],50)
        self.assertEqual(sample['cpu_total_pct'],6.25)
        report=monitor.report()
        self.assertEqual(report['spikes_total'],1)
        self.assertEqual(report['peak']['top_operations'],[
            dict(operation='chat_row_masks',cpu_ms=200.,calls=1),
            dict(operation='hud_globe_render',cpu_ms=30.,calls=1)])
        self.assertEqual(report['peak_ram_bytes'],128*1048576)
        # A delayed UI callback uses actual elapsed time, not a fictitious 500ms.
        monitor.poll(stats,dict(context,state='paused'),wall=12.5,cpu=1.45,memory=memory)
        self.assertEqual(monitor.samples[-1]['interval_ms'],2000)
        self.assertEqual(monitor.samples[-1]['cpu_core_pct'],10)
        self.assertAlmostEqual(monitor.report()['average_cpu_core_pct'],18)
        self.assertEqual(monitor.peak['at'],'sample')

    def test_disabled_no_sampling_and_resume_excludes_gap(self):
        monitor=ResourceMonitor()
        stats=Mock();memory=Mock()
        monitor.poll(stats,{},wall=0,cpu=0,memory=memory)
        stats.cpu_snapshot.assert_not_called();memory.assert_not_called()
        stats.cpu_snapshot.return_value=({},(0,)*7)
        memory.return_value=None
        monitor.enable(True);monitor.poll(stats,{},wall=10,cpu=1,memory=memory)
        monitor.poll(stats,{},wall=11,cpu=1.1,memory=memory)
        monitor.enable(False);monitor.poll(stats,{},wall=20,cpu=5,memory=memory)
        monitor.enable(True);monitor.poll(stats,{},wall=30,cpu=10,memory=memory)
        monitor.poll(stats,{},wall=31,cpu=10.1,memory=memory)
        self.assertEqual(monitor.count,2)
        self.assertEqual(monitor.report()['average_cpu_core_pct'],10)
        self.assertIsNone(monitor.peak_ram)

    def test_bounded_history_preserves_early_peak(self):
        with patch('resource_monitor.LIMIT',3),patch('resource_monitor.SPIKE_LIMIT',2):
            monitor=ResourceMonitor(True)
        stats=PerformanceStats()
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:None)
        cpu=0
        for i in range(1,6):
            cpu+=.8 if i==1 else .4
            monitor.poll(stats,{},wall=i,cpu=cpu,memory=lambda:None)
        report=monitor.report()
        self.assertEqual(report['retained_samples'],3)
        self.assertEqual(report['dropped_old_samples'],2)
        self.assertEqual(report['spikes_total'],5)
        self.assertEqual(len(report['recent_spikes']),2)
        self.assertEqual(report['peak']['cpu_core_pct'],80)

    def test_atomic_latest_report_preserves_previous_on_failure(self):
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:None)
        monitor.poll(stats,{},wall=1,cpu=.46,memory=lambda:100)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'l2-resource-diagnostics.json'
            monitor.save(path)
            self.assertEqual(json.loads(path.read_text())['peak']['cpu_core_pct'],46)
            before=path.read_bytes()
            monitor.poll(stats,{},wall=2,cpu=1,memory=lambda:100)
            with patch('resource_monitor.os.replace',side_effect=OSError('disk')):
                with self.assertRaises(OSError):monitor.save(path)
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(list(Path(d).iterdir()),[path])

    def test_automatic_export_is_optional_and_nonblocking_on_error(self):
        app=DiagnosticActions()
        app.resource_monitor=Mock(count=0)
        app.resource_summary=Mock();app.lifecycle_ui=Mock()
        with tempfile.TemporaryDirectory() as d,patch('diagnostic_ui.evidence_directory',return_value=Path(d)) as folder:
            app.save_resource_diagnostics();folder.assert_not_called()
            app.resource_monitor.count=2
            app.save_resource_diagnostics()
            app.resource_monitor.save.assert_called_once_with(Path(d)/'l2-resource-diagnostics.json')
            app.resource_monitor.save.side_effect=OSError('disk')
            app.save_resource_diagnostics()
            app.lifecycle_ui.assert_called_once()

    def test_status_strip_samples_even_between_visible_refreshes(self):
        monitor=Mock(enabled=True,count=1,spike_count=0,peak=None)
        monitor.poll.return_value=None;monitor.due.return_value=True
        app=SimpleNamespace(resource_monitor=monitor,running=True,pending=0,
                            jobs=Mock(),hud_config={'visible':True,'show_vitals':True,'vital_style':'Globes'},
                            pause_gate=Mock(),capture_state='CHAT HIDDEN')
        app.jobs.qsize.return_value=2
        app.pause_gate.snapshot.return_value=(True,1)
        strip=SimpleNamespace(app=app,next_sample=12)
        with patch('status_strip.performance') as stats,patch('status_strip.working_set') as mem:
            StatusStrip.refresh(strip,now=10)
            monitor.poll.assert_called_once_with(stats,dict(capture_state='CHAT HIDDEN',state='paused',
                             hud_enabled=True,globes_configured=True,queue_batches=2),wall=10,memory=mem)
            stats.operation.assert_not_called()
        monitor.enabled=False;monitor.due.return_value=False;monitor.poll.reset_mock()
        StatusStrip.refresh(strip,now=10)
        monitor.poll.assert_not_called()

    def test_status_strip_does_not_read_context_before_due_sample(self):
        monitor=Mock(enabled=True)
        monitor.due.return_value=False
        app=SimpleNamespace(resource_monitor=monitor,running=True,pending=0,
                            jobs=Mock(),hud_enabled=Mock(),pause_gate=Mock())
        strip=SimpleNamespace(app=app,next_sample=12)
        StatusStrip.refresh(strip,now=10)
        monitor.due.assert_called_once_with(10)
        monitor.poll.assert_not_called()
        app.jobs.qsize.assert_not_called()
        app.hud_enabled.get.assert_not_called()
        app.pause_gate.snapshot.assert_not_called()

    def test_state_summary_uses_weighted_intervals_and_marks_transitions(self):
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        for wall,cpu,state,ram in ((0,0,'idle',100),(1,.1,'idle',101),
                                    (2,.5,'tracking',105),(4,1.1,'tracking',110),
                                    (5,1.2,'paused',111),(6,1.25,'paused',109)):
            monitor.poll(stats,dict(state=state),wall=wall,cpu=cpu,memory=lambda:ram)
        report=monitor.report();b=report['state_summary']
        self.assertEqual(set(b),{'idle','mixed','tracking','paused'})
        self.assertEqual(b['idle']['average_cpu_core_pct'],10)
        self.assertEqual(b['mixed']['samples'],2)
        self.assertEqual(b['mixed']['average_cpu_core_pct'],25)
        self.assertEqual(b['tracking']['observed_seconds'],2)
        self.assertEqual(b['tracking']['average_cpu_core_pct'],30)
        self.assertEqual(b['tracking']['peak_ram_bytes'],110)
        self.assertEqual(b['paused']['average_cpu_core_pct'],5)
        self.assertEqual(report['longest_interval_ms'],2000)
        self.assertEqual(report['delayed_samples'],1)
        self.assertEqual(sum(x['samples'] for x in b.values()),report['samples_total'])
        monitor.reset()
        self.assertEqual(monitor.report()['state_summary'],{})

    def test_four_hour_synthetic_recording_remains_bounded(self):
        from resource_monitor import LIMIT,SPIKE_LIMIT
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        monitor.poll(stats,dict(state='tracking'),wall=0,cpu=0,memory=lambda:100,stamp='baseline')
        cpu=0.
        for i in range(1,28801):
            cpu+=.4 if i==1 else .2 if i%10==0 else .025
            monitor.poll(stats,dict(state='tracking'),wall=i*.5,cpu=cpu,memory=lambda:100,stamp=str(i))
        report=monitor.report()
        self.assertEqual(report['samples_total'],28800)
        self.assertEqual(report['retained_samples'],LIMIT)
        self.assertEqual(report['dropped_old_samples'],28800-LIMIT)
        self.assertEqual(report['spikes_total'],2881)
        self.assertEqual(len(report['recent_spikes']),SPIKE_LIMIT)
        self.assertEqual(report['peak']['cpu_core_pct'],80)
        self.assertEqual(report['peak']['at'],'1')
        self.assertEqual(report['state_summary']['tracking']['observed_seconds'],14400)
        self.assertEqual(report['state_summary']['tracking']['samples'],28800)
        self.assertEqual(report['delayed_samples'],0)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'resource.json';monitor.save(path)
            self.assertLess(path.stat().st_size,3*1024*1024)
            self.assertEqual(json.loads(path.read_text()),report)


    def test_coincident_status_refresh_reuses_current_recorder_queue_and_ram(self):
        monitor=Mock(enabled=True,count=1,spike_count=0,peak=None)
        monitor.due.return_value=True
        monitor.poll.return_value={'queue_batches':2,'ram_bytes':128*1048576}
        app=SimpleNamespace(resource_monitor=monitor,running=True,pending=0,
                            jobs=Mock(),pause_gate=Mock(),hud_config={})
        app.jobs.qsize.side_effect=[2,9]
        app.pause_gate.snapshot.return_value=(False,0)
        strip=SimpleNamespace(app=app,next_sample=0,sampler=Mock(),labels=[Mock() for _ in range(4)])
        strip.sampler.sample.return_value=12.
        with patch('status_strip.performance') as stats,patch('status_strip.working_set') as mem:
            stats.operation.return_value={'p50_ms':20.}
            StatusStrip.refresh(strip,now=10)
            app.jobs.qsize.assert_called_once()
            mem.assert_not_called()
            strip.labels[1].configure.assert_called_once_with(text='RAM 128 MiB')
            strip.labels[2].configure.assert_called_once_with(text='Queue 2')
            # A later visible-only refresh must not use the old recording.
            monitor.due.return_value=False
            mem.return_value=130*1048576
            StatusStrip.refresh(strip,now=12)
            self.assertEqual(app.jobs.qsize.call_count,2)
            mem.assert_called_once()
            strip.labels[1].configure.assert_called_with(text='RAM 130 MiB')
            strip.labels[2].configure.assert_called_with(text='Queue 9')

    def test_status_refresh_with_recorder_baseline_uses_fresh_values(self):
        monitor=Mock(enabled=True,count=0,spike_count=0,peak=None)
        monitor.due.return_value=True;monitor.poll.return_value=None
        app=SimpleNamespace(resource_monitor=monitor,running=True,pending=0,
                            jobs=Mock(),pause_gate=Mock(),hud_config={})
        app.jobs.qsize.side_effect=[1,3]
        app.pause_gate.snapshot.return_value=(False,0)
        strip=SimpleNamespace(app=app,next_sample=0,sampler=Mock(),labels=[Mock() for _ in range(4)])
        strip.sampler.sample.return_value=None
        with patch('status_strip.performance') as stats,patch('status_strip.working_set',return_value=64*1048576) as mem:
            stats.operation.return_value={'p50_ms':None}
            StatusStrip.refresh(strip,now=10)
            self.assertEqual(app.jobs.qsize.call_count,2)
            mem.assert_called_once()
            strip.labels[1].configure.assert_called_once_with(text='RAM 64 MiB')
            strip.labels[2].configure.assert_called_once_with(text='Queue 3')

    def test_sparse_cpu_snapshots_preserve_call_baselines_and_tie_order(self):
        from performance_stats import NAMES
        stats=PerformanceStats()
        self.assertEqual(stats.cpu_snapshot(sparse=True),{})
        self.assertEqual(tuple(stats.cpu_snapshot()),NAMES)
        # Reverse record order; output ties must retain canonical timer order.
        stats.record('hud_globe_render',.1)
        stats.record('chat_row_masks',.1,cpu=0)
        baseline=stats.cpu_snapshot(sparse=True)
        self.assertEqual(baseline,{'hud_globe_render':(0.,1),'chat_row_masks':(0.,1)})
        monitor=ResourceMonitor(True)
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:None)
        for name in ('chat_row_masks','hud_globe_render'):
            stats.record(name,.1,cpu=.05)
        monitor.poll(stats,{},wall=.5,cpu=.2,memory=lambda:None)
        expected=[dict(operation=name,cpu_ms=50.,calls=1) for name in NAMES
                  if name in baseline]
        self.assertEqual(monitor.peak['top_operations'],expected)
        self.assertEqual(baseline['chat_row_masks'],(0.,1))
        self.assertEqual(stats.cpu_snapshot(sparse=True),
                         {k:v for k,v in stats.cpu_snapshot().items() if v[1]})

    def test_nonfinite_clock_and_invalid_ram_break_resource_comparisons(self):
        from resource_monitor import RAM_JUMP_BYTES
        stats=PerformanceStats();monitor=ResourceMonitor(True)
        def tick(w,c,r):return monitor.poll(stats,{},wall=w,cpu=c,memory=lambda:r)
        tick(0,0,100);tick(.5,.05,100)
        for i,bad in enumerate((float('nan'),float('inf'),float('-inf'),-1)):
            wall=2+i*3
            self.assertIsNone(tick(wall,bad,100))
            self.assertIsNone(monitor.previous)
            self.assertIsNone(tick(wall+.5,.1+i,100))
            self.assertIsNotNone(tick(wall+1,.15+i,2*RAM_JUMP_BYTES))
        self.assertIsNone(tick(float('inf'),10,100))
        self.assertIsNone(tick(20,10,100))
        for i,bad in enumerate((float('nan'),float('inf'),-1,True)):
            wall=20.5+i
            self.assertIsNone(tick(wall,10+i,bad)['ram_bytes'])
            tick(wall+.5,10.1+i,4*RAM_JUMP_BYTES)
        self.assertEqual(monitor.ram_jump_count,0)
        json.dumps(monitor.report(),allow_nan=False)

    def test_sample_ocr_activity_uses_counter_deltas_without_extra_snapshot(self):
        from resource_monitor import OCR_ACTIVITY
        stats=PerformanceStats();monitor=ResourceMonitor(True)
        stats.record('vital_ocr_call',.1)
        with patch.object(stats,'cpu_snapshot',wraps=stats.cpu_snapshot) as snapshot:
            monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:None)
            for name in OCR_ACTIVITY:stats.record(name,.1,failed=True)
            first=monitor.poll(stats,{},wall=.5,cpu=.1,memory=lambda:None)
            second=monitor.poll(stats,{},wall=1,cpu=.2,memory=lambda:None)
            self.assertEqual(snapshot.call_count,3)
        self.assertEqual(first['ocr_completed'],[1,1,1,1])
        self.assertEqual(second['ocr_completed'],[0,0,0,0])
        # A replacement counter set is not a negative activity count.
        reset=monitor.poll(PerformanceStats(),{},wall=1.5,cpu=.3,memory=lambda:None)
        self.assertEqual(reset['ocr_completed'],[None,None,None,None])
        self.assertEqual(monitor.report()['ocr_activity_columns'],list(OCR_ACTIVITY))

    def test_working_set_endpoints_survive_eviction_and_memory_read_failure(self):
        with patch('resource_monitor.LIMIT',2):
            monitor=ResourceMonitor(True)
        stats=PerformanceStats()
        monitor.poll(stats,{},wall=0,cpu=0)
        readings=[200,100,OSError('unavailable'),400,None,300]
        memory=Mock(side_effect=readings)
        for i in range(1,7):
            row=monitor.poll(stats,{},wall=i,cpu=i*.1,memory=memory,stamp=str(i))
            if i in (3,5,6):self.assertIsNone(row['ram_jump'])
        result=monitor.report()['working_set_summary']
        self.assertEqual(result['valid_readings'],4)
        self.assertEqual(result['missing_readings'],2)
        self.assertEqual((result['first_bytes'],result['last_bytes'],result['min_bytes'],result['max_bytes']),(200,300,100,400))
        self.assertEqual((result['first_valid_at'],result['last_valid_at']),('1','6'))
        self.assertEqual(result['net_change_bytes'],100)
        self.assertEqual(monitor.count,6)
        self.assertEqual(len(monitor.samples),2)
        monitor.reset()
        self.assertIsNone(monitor.report()['working_set_summary']['net_change_bytes'])

    def test_vital_activity_counters_share_timing_snapshot_and_break_on_reset(self):
        from performance_stats import VITAL_ACTIVITY
        stats=PerformanceStats();m=ResourceMonitor(True)
        stats.record_vital_conflict(2)
        with patch.object(stats,'cpu_snapshot',wraps=stats.cpu_snapshot) as snap:
            m.poll(stats,{},wall=0,cpu=0,memory=lambda:100)
            stats.record_vital_outcome('standard_consensus')
            stats.record_vital_outcome('alternate_consensus')
            stats.record_vital_conflict(1)
            stats.record_vital_outcome('insufficient_remaining_votes')
            row=m.poll(stats,{},wall=1,cpu=.1,memory=lambda:100)
            self.assertEqual(snap.call_count,2)
        self.assertEqual(row['vital_activity'],[1,1,1,0,0,0,1,1])
        self.assertEqual(m.report()['vital_activity_columns'],list(VITAL_ACTIVITY))
        reset=m.poll(PerformanceStats(),{},wall=2,cpu=.2,memory=lambda:100)
        self.assertEqual(reset['vital_activity'],[None,None,None,0,0,0,None,None])
        self.assertIsInstance(stats.cpu_snapshot(),dict)

    def test_report_is_detached_from_live_resource_rows_and_peak_details(self):
        from copy import deepcopy
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:100,gui=lambda:(1,2))
        stats.record('chat_ocr_call',.4,cpu=.3)
        monitor.poll(stats,{'state':'tracking'},wall=1,cpu=.4,memory=lambda:100,gui=lambda:(1,2),stamp='first')
        before=deepcopy(monitor.report())
        report=monitor.report()
        report['samples'][0]['ocr_completed'][0]=999
        report['samples'][0]['gui_objects'][0]=999
        report['peak']['top_operations'][0]['cpu_ms']=999
        report['recent_spikes'].clear()
        self.assertEqual(monitor.report(),before)
        monitor.poll(stats,{},wall=2,cpu=.5,memory=lambda:101,gui=lambda:(2,3),stamp='second')
        self.assertEqual(len(report['samples']),1)
        self.assertEqual(len(monitor.report()['samples']),2)

    def test_resource_detachment_preserves_full_capacity_report_and_aliases(self):
        from copy import deepcopy
        from resource_monitor import LIMIT,detach_resource_data
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:100,gui=lambda:(1,2))
        for n in range(1,LIMIT+4):
            monitor.poll(stats,{'state':'tracking','queue_batches':0},wall=n*.5,
                         cpu=n*.2,memory=lambda:100,gui=lambda:(1,2),stamp=str(n))
        self.assertEqual(len(monitor.samples),LIMIT)
        # The standard recorder schema needs no generic deepcopy calls.
        with patch('resource_monitor.deepcopy',side_effect=AssertionError('Unexpected generic copy')):
            report=monitor.report()
        expected=deepcopy(monitor._report_view())
        self.assertEqual(report,expected)
        self.assertEqual(detach_resource_data(report),expected)
        # Preserve every alias of the recorder's peak/event records, even
        # if the peak has left the retained timeline.
        for name,source in (('recent_spikes',monitor.spikes),('recent_delays',monitor.delays),('recent_ram_jumps',monitor.ram_jumps)):
            for original,detached in zip(source,report[name]):
                if original is monitor.peak:self.assertIs(detached,report['peak'])
                self.assertIsNot(original,detached)
        report['samples'][0]['ocr_completed'][0]=99
        report['peak']['gui_objects'][0]=99
        self.assertEqual(monitor.report(),expected)

    def test_resource_detachment_handles_nested_aliases_cycles_and_unusual_values(self):
        from copy import deepcopy
        from resource_monitor import detach_resource_data,detached_records
        nested={'values':[1,2,None]}
        custom=SimpleNamespace(payload=nested)
        source={'first':nested,'second':nested,'custom':custom,
                'non_string_keys':{1:nested},'tuple':(nested,)}
        source['cycle']=source
        cloned=detach_resource_data(source)
        self.assertIs(cloned['cycle'],cloned)
        self.assertIs(cloned['first'],cloned['second'])
        self.assertIs(cloned['custom'].payload,cloned['first'])
        self.assertIs(cloned['non_string_keys'][1],cloned['first'])
        self.assertIs(cloned['tuple'][0],cloned['first'])
        self.assertIsNot(cloned['first'],nested)
        cloned['first']['values'].append(3)
        self.assertEqual(nested['values'],[1,2,None])
        rows=detached_records(iter([nested,nested]))
        self.assertIs(rows[0],rows[1])
        self.assertEqual(rows,deepcopy([nested,nested]))

    def test_automatic_checkpoint_serializes_without_detaching_or_mutating_rows(self):
        monitor=ResourceMonitor(True);stats=PerformanceStats()
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:100,gui=lambda:(1,2))
        monitor.poll(stats,{'state':'paused'},wall=1,cpu=.4,memory=lambda:100,gui=lambda:(1,2),stamp='one')
        before=monitor.report()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'resource.json'
            with patch('resource_monitor.detach_resource_data',side_effect=AssertionError('Redundant synchronous copy')):
                monitor.save(path)
            self.assertEqual(json.loads(path.read_text()),before)
            self.assertEqual(monitor.report(),before)
            monitor.poll(stats,{},wall=2,cpu=.5,memory=lambda:101,gui=lambda:(2,3),stamp='two')
            self.assertEqual(json.loads(path.read_text()),before)
            self.assertEqual(monitor.report()['samples_total'],2)
