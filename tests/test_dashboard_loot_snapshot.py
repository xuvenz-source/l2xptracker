"""Timer-only overview refreshes reuse derived loot; corrections invalidate it."""
import unittest
from collections import Counter
from types import SimpleNamespace
from unittest.mock import Mock,patch
from prestige_dashboard import DashboardLootSnapshot,RecentLoot,personal_loot,recent_loot
from tracker import App

def event(kind='item',name='Stem',qty=2,who='You'):
    return ('t',kind,who,name,qty,0,'')

class DashboardLootCacheTests(unittest.TestCase):
    def test_timer_only_refresh_skips_history_and_totals_scans(self):
        events=[event()]+[event('xp','XP / SP',10)]*255
        totals=Counter({('You','Stem'):2,('You','XP / SP'):2550})
        cache=DashboardLootSnapshot()
        with patch('prestige_dashboard.personal_loot',wraps=personal_loot) as counts,patch('prestige_dashboard.recent_loot',wraps=recent_loot) as recent:
            initial=cache.get(totals,events)
            self.assertEqual(initial,(2,1,(('Stem',2),)))
            for _ in range(100):self.assertIs(cache.get(totals,events),initial)
            counts.assert_called_once();recent.assert_called_once()
            # The old acquisition ages out of the same 256-row lookback.
            events.append(event('xp','XP / SP',10))
            self.assertEqual(cache.get(totals,events),(2,1,()))
            self.assertEqual(recent.call_count,2)

    def test_same_length_correction_explicitly_invalidates_and_replacement_rebuilds(self):
        events=[event()];totals=Counter({('You','Stem'):2})
        cache=DashboardLootSnapshot();cache.get(totals,events)
        events[0]=event(qty=5);totals['You','Stem']=5;cache.invalidate()
        self.assertEqual(cache.get(totals,events),(5,1,(('Stem',5),)))
        self.assertEqual(cache.get(Counter(),[]),(0,0,()))
        self.assertEqual(cache.get(Counter({('You','Ore'):3}),[event(name='Ore',qty=3)]),(3,1,(('Ore',3),)))

    def test_app_refresh_invalidates_in_place_corrections(self):
        app=App.__new__(App);app.dashboard_loot_snapshot=DashboardLootSnapshot()
        app.events=[event()];app.totals=Counter({('You','Stem'):2})
        app.dashboard_loot_snapshot.get(app.totals,app.events)
        app.session_statistics=Mock(return_value=SimpleNamespace(kills=0))
        app.present=Mock()
        app.events[0]=event(qty=7);app.totals['You','Stem']=7
        app.refresh_totals()
        self.assertEqual(app.dashboard_loot_snapshot.get(app.totals,app.events),(7,1,(('Stem',7),)))

    def test_precomputed_display_retries_and_standalone_api_stays_current(self):
        panel=RecentLoot.__new__(RecentLoot);panel.last=None
        panel.rows=[(Mock(),Mock()) for _ in range(4)]
        old=[event()]
        with patch('prestige_dashboard.set_text') as write:
            panel.update_events(old)
            write.reset_mock()
            panel.update_rows((('Stem',2),))
            write.assert_not_called()
            write.side_effect=RuntimeError('widget')
            with self.assertRaises(RuntimeError):panel.update_rows((('Ore',3),))
            write.side_effect=None
            panel.update_rows((('Ore',3),))
            self.assertEqual(panel.last_rows,(('Ore',3),))
            panel.update_events(old)
            self.assertEqual(panel.last_rows,(('Stem',2),))

    def test_live_overview_reuses_snapshot_and_refreshes_on_append(self):
        app=App.__new__(App);app.events=[event()];app.totals=Counter({('You','Stem'):2})
        app.started=None;app.recent_loot=Mock();app.present=lambda name,fn,*args,**kw:fn(*args,**kw)
        app.update_drop_targets=Mock()
        with patch('prestige_dashboard.recent_loot',wraps=recent_loot) as recent:
            for _ in range(50):app.refresh_live_presentation()
            recent.assert_called_once()
            app.recent_loot.update_rows.assert_called_with((('Stem',2),))
            app.events.append(event(name='Ore',qty=3));app.totals['You','Ore']=3
            app.refresh_live_presentation()
            self.assertEqual(recent.call_count,2)
            app.recent_loot.update_rows.assert_called_with((('Ore',3),('Stem',2)))
