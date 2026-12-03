import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from hud_pair import HudPair


class HudFaultTests(unittest.TestCase):
    def test_failed_loot_panel_does_not_disable_others(self):
        primary,loot,main=Mock(),Mock(),Mock()
        for panel in (primary,loot,main):panel.shown=False
        pair=HudPair(primary,loot,main)
        pair.configure_layout(dict(show_xp=True,show_loot=True))
        pair.panel_guard.clock=Mock(return_value=0)
        pair.panel_guard.on_failure=Mock()
        pair.panel_guard.on_recovery=Mock()
        loot.update.side_effect=RuntimeError('render failure')
        api=Mock()
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1)
        for _ in range(2):pair.update(api,target,{},True,100,20,30)
        self.assertEqual(main.update.call_count,2)
        self.assertEqual(primary.update.call_count,2)
        loot.update.assert_called_once()
        self.assertEqual(loot.hide.call_count,2)
        pair.panel_guard.on_failure.assert_called_once()
        loot.update.side_effect=None
        pair.panel_guard.clock.return_value=5
        pair.update(api,target,{},True,100,20,30)
        self.assertEqual(loot.update.call_count,2)
        pair.panel_guard.on_recovery.assert_called_once_with('Adena / Loot')

    def test_hide_failure_propagates_to_outer_safety_handler(self):
        primary,loot=Mock(),Mock()
        primary.shown=loot.shown=False
        pair=HudPair(primary,loot)
        pair.configure_layout(dict(show_xp=True,show_loot=True))
        loot.update.side_effect=RuntimeError('render failure')
        loot.hide.side_effect=RuntimeError('hide failure')
        api=Mock()
        api.geometry.return_value=(0,0,1000,700)
        with self.assertRaisesRegex(RuntimeError,'hide failure'):
            pair.update(api,SimpleNamespace(hwnd=1),{},True,100,20,30)

    def test_failed_target_layout_is_retried_without_committing_snapshot(self):
        primary,loot=Mock(),Mock();loot.hwnd=1
        pair=HudPair(primary,loot)
        pair.configure_layout(dict(show_loot=True))
        loot.configure_layout.reset_mock()
        loot.configure_layout.side_effect=RuntimeError('layout failure')
        rows=[('Wolf · Stem','~20 kills')]
        with self.assertRaisesRegex(RuntimeError,'layout failure'):
            pair.set_targets('Wolf',rows)
        self.assertEqual(pair.details,[])
        self.assertEqual(pair.title,'ADENA / LOOT')
        loot.configure_layout.side_effect=None
        pair.set_targets('Wolf',rows)
        self.assertEqual(loot.configure_layout.call_count,2)
        self.assertEqual(pair.details,rows)
        self.assertEqual(loot.detail_rows,rows)
        pair.set_targets('Wolf',rows)
        self.assertEqual(loot.configure_layout.call_count,2)
        loot.u.InvalidateRect.assert_called_once()

    def test_reverted_targets_repair_partial_native_update(self):
        primary,loot=Mock(),Mock();loot.hwnd=1
        pair=HudPair(primary,loot)
        pair.configure_layout(dict(show_loot=True))
        original=[('Wolf · Stem','~20 kills')]
        pair.set_targets('Wolf',original)
        loot.u.InvalidateRect.side_effect=RuntimeError('redraw failure')
        with self.assertRaisesRegex(RuntimeError,'redraw failure'):
            pair.set_targets('Bear',[('Bear · Ore','~10 kills')])
        self.assertEqual(pair.details,original)
        self.assertNotEqual(loot.detail_rows,original)
        loot.u.InvalidateRect.side_effect=None
        pair.set_targets('Wolf',original)
        self.assertEqual(loot.detail_rows,original)
        self.assertEqual(pair.title,'ADENA / LOOT • Wolf')
        self.assertFalse(pair._target_pending)
        self.assertEqual(loot.configure_layout.call_args.args[1:],
                         ('ADENA / LOOT • Wolf',1))
