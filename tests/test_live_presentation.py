import queue
import unittest
from collections import Counter
from decimal import Decimal
from unittest.mock import Mock
from tracker import App
from review import ReviewQueue
from presentation_guard import PresentationGuard
from prestige_dashboard import SessionPanel


class LivePresentationTests(unittest.TestCase):
    def test_failed_dashboard_does_not_stop_or_lose_rewards(self):
        app=App.__new__(App)
        app.inbox=queue.Queue()
        app.reviews=ReviewQueue()
        app.events=[];app.raw=[];app.totals=Counter()
        app.gaps=0;app.pending=2;app.running=True;app.closing=False
        app.session_id='session';app.started=0;app.active_seconds=30.0
        app.last_archive_save=-1000000;app.kills=0
        app.consumable_report={'cost':Decimal('12.50'),'unpriced':0}
        app.record_monster_context=Mock();app.update_drop_targets=Mock()
        app.refresh_totals=Mock();app.append=Mock();app.save_session=Mock(return_value=True)
        app.stop=Mock();app.stats=Mock();app.root=Mock()
        app.pause_gate=Mock();app.pause_gate.snapshot.return_value=(False,0)
        app.current_party_report=Mock(return_value={})
        app.dashboard=Mock()
        app.dashboard.update_metrics.side_effect=TypeError('simulated display error')
        app.presentation_guard=PresentationGuard(Mock(),Mock(),clock=Mock(return_value=0))
        # Keep party summary outside the scope of this fault injection.
        from unittest.mock import patch
        with patch('tracker.party_summary',return_value=''):
            for amount in (111,222):
                app.inbox.put(('line',('t',f'You have obtained {amount} Adena.')))
                app.tick()
        self.assertEqual(app.totals['You','Adena'],333)
        self.assertEqual(len(app.events),2)
        self.assertEqual(len(app.raw),2)
        self.assertTrue(app.running)
        self.assertEqual(app.pending,2)
        app.stop.assert_not_called()
        self.assertEqual(app.save_session.call_count,2)
        app.dashboard.update_metrics.assert_called_once()
        app.presentation_guard.on_failure.assert_called_once()
        self.assertEqual(app.presentation_guard.on_failure.call_args.args[0],'Dashboard cards')
        self.assertEqual(app.update_drop_targets.call_count,2)

    def test_prestige_session_panel_accepts_fractional_cost(self):
        panel=SessionPanel.__new__(SessionPanel)
        # Inspect formatting through a lightweight fake widget map rather
        # than launching a second desktop window.
        from unittest.mock import patch
        with patch('prestige_dashboard.set_text') as update:
            panel.values={k:Mock() for k in ('xp','sp','adena','loot','xp_rate','sp_rate','adena_rate','net','kills')}
            panel.update_metrics(30.0,100,5,20,2,1,Decimal('12.50'),1)
            update.assert_any_call(panel.values['net'],'900*')

    def test_activity_and_review_display_failures_preserve_rewards_and_final_save(self):
        app=App.__new__(App)
        app.inbox=queue.Queue(); app.reviews=ReviewQueue()
        app.events=[]; app.raw=[]; app.totals=Counter()
        app.gaps=0; app.pending=2; app.running=True; app.closing=False
        app.session_id='session'; app.started=None; app.last_archive_save=0
        app.record_monster_context=Mock(); app.update_drop_targets=Mock()
        app.refresh_totals=Mock(); app.refresh_reviews=Mock(side_effect=RuntimeError('review widget'))
        app.append=Mock(side_effect=RuntimeError('activity widget'))
        app.save_session=Mock(return_value=True); app.finalize_ocr_evidence=Mock(return_value=True)
        app.start_btn=Mock(); app.status=Mock(); app.root=Mock()
        app.stop=Mock(side_effect=lambda: setattr(app,'running',False))
        app.presentation_guard=PresentationGuard(Mock(),Mock(),clock=Mock(return_value=0))
        for entry in (
            ('line',('t1','You have obtained 111 Adena.')),
            ('gap','capture gap'),
            ('uncertain:adena',('t2','uncertain amount')),
            ('xp_partial',('t3','You have acquired 382 XP; SP unknown. [SP conflict: 19 / 18]')),
            ('template_line',('t4','You have obtained 222 Adena.')),
            ('done','capture'),('done','ocr'),
        ):
            app.inbox.put(entry)
        app.tick()
        self.assertEqual(app.totals['You','Adena'],333)
        self.assertEqual(app.totals['You','XP / SP'],382)
        self.assertEqual(app.totals['You','SP'],0)
        self.assertEqual(len(app.events),3)
        self.assertEqual(len(app.raw),5)
        self.assertEqual([r[1] for r in app.raw],['parsed','gap','uncertain','xp_partial','template'])
        self.assertEqual(app.gaps,3)
        self.assertEqual(len(app.reviews.pending),2)
        self.assertEqual(app.pending,0)
        self.assertTrue(app.inbox.empty())
        app.stop.assert_called_once()  # normal worker completion, not widget failure
        app.refresh_totals.assert_called_once()
        app.finalize_ocr_evidence.assert_called_once()
        app.save_session.assert_called_once_with(quiet=False)
        app.append.assert_called_once()
        app.refresh_reviews.assert_called_once()
        self.assertEqual([c.args[0] for c in app.presentation_guard.on_failure.call_args_list],
                         ['Activity log','Review list'])
        self.assertTrue(app._inbox_reviews_dirty)
        app.refresh_reviews.side_effect=None
        app.presentation_guard.clock.return_value=5
        app.tick()  # no new OCR messages; repair stale review display
        self.assertFalse(app._inbox_reviews_dirty)
        self.assertEqual(app.refresh_reviews.call_count,2)
        app.presentation_guard.on_recovery.assert_called_once_with('Review list')
        app.save_session.assert_called_once_with(quiet=False)

    def test_pause_and_resume_survive_broken_activity_widget(self):
        from session_pause import PauseGate
        app=App.__new__(App)
        app.running=True; app.pause_gate=PauseGate()
        app.pause_btn=Mock(); app.status=Mock()
        app.append=Mock(side_effect=RuntimeError('activity widget'))
        app.presentation_guard=PresentationGuard(Mock(),Mock(),clock=Mock(return_value=0))
        app.toggle_pause()
        self.assertEqual(app.pause_gate.snapshot(),(True,1))
        app.pause_btn.config.assert_called_with(text='Resume')
        app.toggle_pause()
        self.assertEqual(app.pause_gate.snapshot(),(False,2))
        app.pause_btn.config.assert_called_with(text='Pause')
        app.append.assert_called_once()
        app.presentation_guard.on_failure.assert_called_once()

    def test_reward_table_failure_keeps_derived_statistics_and_retries(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        app=App.__new__(App)
        app.events=[]; app.totals=Counter({('You','Adena'):333})
        app.tree=Mock(); app.loot_status=Mock(); app.cost_status=Mock()
        app.consumable_tree=Mock(); app.active_seconds=30
        costs={'rows':[],'cost':Decimal('12.50'),'unpriced':0}
        loot={'rows':[]}
        app.session_statistics=Mock(return_value=SimpleNamespace(kills=7,cost=costs,loot=loot))
        app.current_party_report=Mock(return_value={})
        app.presentation_guard=PresentationGuard(Mock(),Mock(),clock=Mock(return_value=0))
        with patch('tracker.sync_rows',side_effect=RuntimeError('native table fault')) as sync, \
             patch('tracker.party_rows',return_value=[]), \
             patch('tracker.cost_summary',return_value='cost'), \
             patch('tracker.loot_summary',return_value='loot'):
            app.refresh_totals()
            self.assertEqual(app.kills,7)
            self.assertIs(app.consumable_report,costs)
            self.assertIs(app.loot_report,loot)
            self.assertTrue(app._reward_table_dirty)
            self.assertFalse(app.present('Reward tables',app.render_reward_tables))
            sync.assert_called_once()
            app.presentation_guard.clock.return_value=5
            sync.side_effect=None
            self.assertTrue(app.present('Reward tables',app.render_reward_tables))
            self.assertFalse(app._reward_table_dirty)
        app.session_statistics.assert_called_once()
        app.presentation_guard.on_recovery.assert_called_once_with('Reward tables')

    def test_reward_tables_skip_unchanged_native_rows_but_refresh_summaries(self):
        from unittest.mock import patch
        app=App.__new__(App)
        app.totals=Counter({('You','Adena'):333})
        app.tree=Mock();app.consumable_tree=Mock()
        app.cost_status=Mock();app.loot_status=Mock()
        app.consumable_report={'rows':[],'cost':Decimal('0'),'unpriced':0}
        app.loot_report={'rows':[]}
        app.active_seconds=30
        app.current_party_report=Mock(return_value={})
        with patch('tracker.sync_rows') as sync,patch('tracker.party_rows',return_value=[]), \
             patch('tracker.cost_summary',return_value='cost') as cost,patch('tracker.loot_summary',return_value='loot') as loot:
            app.render_reward_tables()
            self.assertEqual(sync.call_count,2)
            app.active_seconds=31
            app.totals['You','XP / SP']=100
            app.render_reward_tables()
            self.assertEqual(sync.call_count,2)
            self.assertEqual(cost.call_count,2)
            self.assertEqual(loot.call_count,2)
            app.totals['You','Adena']=334
            app.render_reward_tables()
            self.assertEqual(sync.call_count,3)
            self.assertIs(sync.call_args.args[0],app.tree)
            self.assertEqual(sync.call_args.args[1],((('reward','You','Adena'),('You','Adena','334')),))
            app._reward_table_snapshots={}
            app.render_reward_tables()
            self.assertEqual(sync.call_count,5)
        self.assertFalse(app._reward_table_dirty)

    def test_checkpoint_failure_does_not_escape_broken_log(self):
        from unittest.mock import patch
        app=App.__new__(App)
        app.session_id='session'; app.session_date='2026-11-30T12:00:00'
        app.archive=Mock(); app.archive.save.side_effect=OSError('disk unavailable')
        app.append=Mock(side_effect=RuntimeError('activity widget'))
        app.presentation_guard=PresentationGuard(Mock(),Mock(),clock=Mock(return_value=0))
        with patch('tracker.snapshot',return_value={'events':[]}),patch('tracker.diagnostic') as diagnostic:
            self.assertFalse(app.save_session(quiet=True))
            diagnostic.assert_called_once()
        app.archive.save.assert_called_once()
        app.append.assert_called_once()
        self.assertEqual(app.session_id,'session')

