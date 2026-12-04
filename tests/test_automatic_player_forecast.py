"""Regression coverage for automatic next-level forecasts after frame calibration."""
import queue
import time
import unittest
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from unittest.mock import Mock,patch
from leveling import Progress,binding_for,eta
from player_ui import PlayerStatus
from region_editor import calibration_data,verified_auto_reading
from sp_forecast import kills_label,reward_stats
from test_v06 import TARGET,REG

def draft():
    regions={'chat':dict(REG),'level':dict(left=10,top=10,width=18,height=17),
             'percent':dict(left=100,top=70,width=80,height=14)}
    regions['_verified_player']=dict(regions={k:deepcopy(regions[k]) for k in ('level','percent')},
        values=dict(level=20,percent=Decimal('54.40')),seen=time.monotonic())
    return regions

class AutomaticPlayerForecastTests(unittest.TestCase):
    def test_verified_frame_enables_auto_without_persisting_snapshot(self):
        regions=draft()
        _,status=calibration_data(TARGET,regions,18,dict(mode='manual',cap=60,interval=2))
        self.assertEqual(status['mode'],'auto')
        self.assertEqual(set(status['regions']),{'level','percent'})
        self.assertNotIn('_verified_player',status)
        self.assertNotIn('_verified_player',status['regions'])

    def test_edited_digit_crop_invalidates_calibration_seed(self):
        regions=draft()
        regions['level']['left']+=1
        self.assertIsNone(verified_auto_reading(regions))
        _,status=calibration_data(TARGET,regions,18,dict(mode='manual',cap=60,interval=2))
        self.assertEqual(status['mode'],'manual')

    def make_player(self,regions):
        p=PlayerStatus.__new__(PlayerStatus)
        _,p.config=calibration_data(TARGET,regions,18,dict(mode='manual',cap=60,interval=2))
        p.app=Mock()
        p.app.target=TARGET;p.app.running=True;p.app.pending=2;p.app.active_seconds=60
        p.app.selecting=False;p.app.pause_gate.snapshot.return_value=(False,0)
        p.app.totals=Counter({('You','XP / SP'):321})
        p.app.events=[('t','xp','You','XP / SP',321,12,'fixture')]
        p.app.sp_anchor=None;p.app.sp_live=True
        p.progress=Progress();p.progress.manual(19,Decimal('10'),0)
        p.manual_anchor='old';p.manual_xp_cache=99;p.next_read=100
        p.last_binding=binding_for(TARGET);p.calibration_results=queue.Queue()
        p.results=queue.Queue();p.busy=True
        p.sp_cache=None;p.sp_next=None;p.mode=Mock()
        for name in ('source','summary','details','percent_var','sp_summary','sp_projection','sp_context'):
            setattr(p,name,Mock())
        return p

    def test_auto_seed_populates_both_hud_forecasts_without_manual_input(self):
        regions=draft();p=self.make_player(regions)
        seed=verified_auto_reading(regions)
        self.assertTrue(p.seed_auto_calibration(seed))
        self.assertIsNone(p.progress.manual_total)
        self.assertIsNone(p.manual_anchor)
        self.assertEqual(p.progress.seen,seed['seen'])
        p.mode.set.assert_called_once_with('auto')
        p.tick()
        label,remaining=eta(20,Decimal('54.40'),321,60,60)
        self.assertEqual(p.widgets['eta'],('NEXT LVL',label))
        self.assertEqual(p.widgets['killsnext'],('KILLS LEFT',kills_label(reward_stats(p.app.events),remaining)))
        self.assertTrue(p.widgets['killsnext'][1].startswith('~'))
        # Ordinary verified live reads can update the automatic progress.
        p.progress.observe(20,Decimal('54.55'),60)
        self.assertEqual(p.progress.percent,Decimal('54.55'))

    def test_old_calibration_snapshot_is_marked_stale(self):
        regions=draft();regions['_verified_player']['seen']-=60
        p=self.make_player(regions)
        self.assertTrue(p.seed_auto_calibration(verified_auto_reading(regions)))
        p.tick()
        self.assertTrue(p.widgets['eta'][1].endswith('*'))
        self.assertTrue(p.widgets['killsnext'][1].endswith('*'))

    def test_out_of_cap_seed_is_not_used(self):
        regions=draft();p=self.make_player(regions)
        p.config['cap']=19
        self.assertFalse(p.seed_auto_calibration(verified_auto_reading(regions)))
        self.assertIsNone(p.progress.level)
        self.assertIsNone(p.progress.manual_total)

    def test_status_diagnostic_distinguishes_rejected_and_confirmed_pairs(self):
        regions=draft();p=self.make_player(regions)
        p.seed_auto_calibration(verified_auto_reading(regions))
        p.generation=1
        p.next_read=time.monotonic()+100
        for level,percent in ((None,None),(None,Decimal('54.40')),(20,None),(61,Decimal('54.40')),(21,Decimal('1.00')),(20,Decimal('54.55'))):
            p.results.put((1,level,percent))
        p.results.put((0,19,Decimal('50.00')))  # obsolete generation
        with patch('player_ui.TAHOMA_EXPERIMENT',True),patch('player_ui.diagnostic_count') as count:
            p.tick()
        self.assertEqual([c.args[0] for c in count.call_args_list],[
            'player_status_both_unreadable','player_status_level_unreadable',
            'player_status_percent_unreadable','player_status_outside_cap',
            'player_status_awaiting_confirmation','player_status_confirmed'])
        self.assertEqual(p.progress.level,20)
        self.assertEqual(p.progress.percent,Decimal('54.55'))

    def test_status_thread_start_failure_does_not_leave_monitor_busy(self):
        regions=draft();p=self.make_player(regions)
        p.seed_auto_calibration(verified_auto_reading(regions))
        p.generation=1;p.busy=False
        p.app.pause_gate.capture_policy.return_value=(False,0,False)
        with patch('player_ui.threading.Thread',side_effect=RuntimeError('thread unavailable')),patch('player_ui.TAHOMA_EXPERIMENT',True),patch('player_ui.diagnostic_count') as count:
            p.tick()
        self.assertFalse(p.busy)
        self.assertGreater(p.next_read,0)
        count.assert_called_once_with('player_status_worker_start_error')
        p.next_read=0
        with patch('player_ui.threading.Thread') as thread:
            p.tick()
        thread.return_value.start.assert_called_once()
        self.assertTrue(p.busy)

    def test_capture_outcomes_are_not_counted_as_unreadable_digits(self):
        regions=draft();p=self.make_player(regions)
        p.seed_auto_calibration(verified_auto_reading(regions))
        p.generation=1;p.next_read=time.monotonic()+100
        old_seen=p.progress.seen
        for reason in ('capture_unavailable','capture_error','capture_invalidated'):
            p.results.put((1,None,None,reason))
        p.results.put((0,None,None,'capture_unavailable'))
        p.results.put((1,None,None,None))
        with patch('player_ui.TAHOMA_EXPERIMENT',True),patch('player_ui.diagnostic_count') as count:
            p.tick()
        self.assertEqual([c.args[0] for c in count.call_args_list],[
            'player_status_capture_unavailable','player_status_capture_error',
            'player_status_capture_invalidated','player_status_both_unreadable'])
        self.assertEqual(p.progress.seen,old_seen)
        self.assertEqual(p.progress.percent,Decimal('54.40'))
        self.assertIsNone(p.last_capture_issue)

    def test_stale_capture_issue_retains_last_verified_progress(self):
        regions=draft();regions['_verified_player']['seen']-=60
        p=self.make_player(regions);p.seed_auto_calibration(verified_auto_reading(regions))
        p.generation=1;p.next_read=time.monotonic()+100
        p.results.put((1,None,None,'capture_unavailable'))
        p.tick()
        self.assertEqual(p.progress.percent,Decimal('54.40'))
        self.assertTrue(p.widgets['eta'][1].endswith('*'))
        self.assertIn('capture unavailable',p.source.set.call_args.args[0])

    def test_capture_interruption_details_are_additional_and_generation_scoped(self):
        from window_focus import capture_interruption
        self.assertEqual(capture_interruption('Paused — Lineage 2 is not focused. Return to the game to resume.'),'not_focused')
        self.assertEqual(capture_interruption('Chat hidden (covered). Time continues; rewards resume when chat is visible.'),'covered')
        self.assertEqual(capture_interruption(None),'geometry_changed_during_capture')
        self.assertEqual(capture_interruption('private unrecognised message'),'other')
        regions=draft();p=self.make_player(regions)
        p.seed_auto_calibration(verified_auto_reading(regions))
        p.generation=1;p.next_read=time.monotonic()+100
        p.results.put((1,None,None,'capture_unavailable','covered'))
        p.results.put((0,None,None,'capture_unavailable','size_changed'))
        p.results.put((1,None,None,'capture_invalidated','not_focused'))
        with patch('player_ui.TAHOMA_EXPERIMENT',True),patch('player_ui.diagnostic_count') as count:
            p.tick()
        self.assertEqual([c.args[0] for c in count.call_args_list],[
            'player_status_capture_unavailable','player_status_interruption_covered',
            'player_status_capture_invalidated'])


    def test_sp_presentation_reuses_projection_on_unchanged_timer_ticks(self):
        from sp_forecast import project
        p=self.make_player(draft());p.seed_auto_calibration(verified_auto_reading(draft()))
        p.app.sp_anchor=dict(balance=100,at='')
        p.widgets={}
        with patch('player_ui.project',wraps=project) as forecast:
            p.update_sp(1000,False)
            initial=dict(p.widgets)
            for _ in range(100):
                p.widgets={};p.app.active_seconds+=.1
                p.update_sp(1000,False)
                self.assertEqual(p.widgets,initial)
            forecast.assert_called_once()
            p.update_sp(900,False)
            self.assertEqual(forecast.call_count,2)
            p.update_sp(900,True)
            self.assertTrue(p.widgets['spnext'][1].endswith('*'))
            self.assertEqual(forecast.call_count,3)
            # A same-length history correction explicitly invalidates stats.
            p.app.events[0]=('t','xp','You','XP / SP',321,24,'corrected')
            p.sp_cache=None;p.update_sp(900,True)
            self.assertEqual(p.widgets['sp'],('SP GAINED','24'))
            self.assertEqual(forecast.call_count,4)
            p.app.sp_anchor=dict(balance=500,at='t')
            p.sp_cache=None;p.update_sp(900,True)
            self.assertEqual(forecast.call_count,5)
            p.app.running=False;p.sp_next=1000;p.update_sp(900,True)
            self.assertIn('Next session balance set to 1,000 SP',p.sp_context.set.call_args.args[0])
            p.config['cap']=p.progress.level;p.update_sp(900,True)
            self.assertEqual(p.widgets['killsnext'],('KILLS LEFT','MAX'))

    def test_cached_sp_display_retries_failed_widget_write(self):
        from sp_forecast import project
        p=self.make_player(draft());p.widgets={}
        with patch('player_ui.project',wraps=project) as forecast:
            p.sp_projection.set.side_effect=RuntimeError('widget unavailable')
            with self.assertRaisesRegex(RuntimeError,'widget unavailable'):
                p.update_sp(1000,False)
            p.sp_projection.set.side_effect=None
            p.update_sp(1000,False)
            forecast.assert_called_once()
            self.assertIn('killsnext',p.widgets)

    def test_sp_projection_respects_decimal_context_changes(self):
        from decimal import localcontext,ROUND_DOWN
        from sp_forecast import project
        p=self.make_player(draft());p.widgets={}
        with patch('player_ui.project',wraps=project) as forecast:
            p.update_sp(1000,False)
            with localcontext() as ctx:
                ctx.rounding=ROUND_DOWN
                p.update_sp(1000,False)
                p.update_sp(1000,False)
            self.assertEqual(forecast.call_count,2)

    def test_exact_cache_hit_refreshes_only_already_confirmed_progress(self):
        from session_pause import PauseGate
        from status_read_cache import StatusWitness,status_context
        p=self.make_player(draft());p.seed_auto_calibration(verified_auto_reading(draft()))
        p.app.pause_gate=PauseGate();p.app.run_id=7;p.generation=1
        p.next_read=time.monotonic()+100
        ctx=status_context(1,7,TARGET,p.config['regions'],0,False,p.config['cap'])
        witness=StatusWitness(ctx,(),(20,Decimal('54.40')),time.monotonic())
        p.results.put((1,20,Decimal('54.40'),None,None,witness,False))
        p.tick()
        self.assertIs(p.status_witness,witness)
        p.results.put((1,20,Decimal('54.40'),None,None,witness,True))
        with patch('player_ui.TAHOMA_EXPERIMENT',True),patch('player_ui.diagnostic_count') as count:
            p.tick()
        self.assertIs(p.status_witness,witness)
        self.assertIn('player_status_exact_cache_hit',[c.args[0] for c in count.call_args_list])
        self.assertEqual(p.progress.percent,Decimal('54.40'))
        # An unusual reading requiring confirmation must not be confirmed
        # using an old cached result, even if queued before the change.
        p.progress.candidate=(21,Decimal('1.00'),time.monotonic())
        p.results.put((1,20,Decimal('54.40'),None,None,witness,True))
        with patch.object(p.progress,'observe',wraps=p.progress.observe) as observe:
            p.tick()
            observe.assert_not_called()
        self.assertIsNone(p.status_witness)
        self.assertIsNotNone(p.progress.candidate)

    def test_cache_hit_rejected_after_pause_revision_or_expiry(self):
        from session_pause import PauseGate
        from status_read_cache import StatusWitness,status_context,STATUS_CACHE_SECONDS
        p=self.make_player(draft());p.seed_auto_calibration(verified_auto_reading(draft()))
        p.app.pause_gate=PauseGate();p.app.run_id=7;p.generation=1
        p.next_read=time.monotonic()+100
        ctx=status_context(1,7,TARGET,p.config['regions'],0,False,p.config['cap'])
        witness=StatusWitness(ctx,(),(20,Decimal('54.40')),time.monotonic())
        p.status_witness=witness
        p.app.pause_gate.toggle();p.app.pause_gate.toggle()
        p.results.put((1,20,Decimal('54.40'),None,None,witness,True))
        with patch.object(p.progress,'observe',wraps=p.progress.observe) as observe:
            p.tick()
            observe.assert_not_called()
        self.assertIsNone(p.status_witness)
        ctx=status_context(1,7,TARGET,p.config['regions'],2,False,p.config['cap'])
        expired=StatusWitness(ctx,(),witness.values,time.monotonic()-STATUS_CACHE_SECONDS-1)
        p.status_witness=expired
        p.results.put((1,20,Decimal('54.40'),None,None,expired,True))
        with patch.object(p.progress,'observe',wraps=p.progress.observe) as observe:
            p.tick()
            observe.assert_not_called()
        self.assertIsNone(p.status_witness)

    def test_fresh_status_delivery_rechecks_context_even_without_cache_witness(self):
        from session_pause import PauseGate
        from status_read_cache import status_context
        for change in ('none','pause_resume','focus_policy','run','region','cap','stopped','selecting'):
            with self.subTest(change=change):
                p=self.make_player(draft());p.seed_auto_calibration(verified_auto_reading(draft()))
                p.app.pause_gate=PauseGate();p.app.run_id=7;p.generation=1
                p.next_read=time.monotonic()+100
                ctx=status_context(1,7,TARGET,p.config['regions'],0,False,p.config['cap'])
                p.results.put((1,20,Decimal('54.55'),None,None,None,False,ctx))
                if change=='pause_resume':
                    p.app.pause_gate.toggle();p.app.pause_gate.toggle()
                elif change=='focus_policy':p.app.pause_gate.set_focus_policy(True)
                elif change=='run':p.app.run_id=8
                elif change=='region':p.config['regions']['level']['left']+=1
                elif change=='cap':p.config['cap']=59
                elif change=='stopped':p.app.running=False
                elif change=='selecting':p.app.selecting=True
                with patch('player_ui.TAHOMA_EXPERIMENT',True),patch('player_ui.diagnostic_count') as count:
                    p.tick()
                self.assertFalse(p.busy)
                self.assertEqual(p.progress.percent,Decimal('54.55' if change=='none' else '54.40'))
                if change!='none':
                    self.assertIsNone(p.status_witness)
                    self.assertEqual(p.last_capture_issue,'capture_invalidated')
                    count.assert_called_once_with('player_status_capture_invalidated')
