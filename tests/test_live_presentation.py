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
