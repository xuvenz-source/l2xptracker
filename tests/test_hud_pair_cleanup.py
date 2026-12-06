"""A failed native overlay cleanup must not strand its peers."""
import unittest
from unittest.mock import Mock,patch
from hud_pair import HudPair


class HudPairCleanupTests(unittest.TestCase):
    def pair(self):
        panels=[Mock() for _ in range(6)]
        pair=HudPair(*panels[:4])
        pair.globes={'hp':panels[4],'mp':panels[5]}
        return pair,panels

    def test_every_panel_closes_in_normal_ownership_order(self):
        pair,panels=self.pair()
        order=[]
        for i,panel in enumerate(panels):panel.close.side_effect=lambda i=i:order.append(i)
        pair.close()
        self.assertEqual(order,list(range(6)))

    def test_each_failure_still_attempts_all_other_panels(self):
        for i in range(6):
            pair,panels=self.pair()
            error=RuntimeError('native failure '+str(i))
            panels[i].close.side_effect=error
            with patch('hud_pair.diagnostic') as log:
                with self.assertRaises(RuntimeError) as caught:pair.close()
                self.assertIs(caught.exception,error)
                log.assert_called_once()
                for panel in panels:panel.close.assert_called_once()

    def test_multiple_failures_preserve_first_exception(self):
        pair,panels=self.pair()
        first=RuntimeError('first')
        panels[0].close.side_effect=first
        panels[4].close.side_effect=RuntimeError('HP failure')
        with patch('hud_pair.diagnostic') as log:
            with self.assertRaises(RuntimeError) as caught:pair.close()
            self.assertIs(caught.exception,first)
            self.assertEqual(log.call_count,2)
        panels[5].close.assert_called_once()

    def test_optional_panels_can_be_absent(self):
        primary,loot=Mock(),Mock()
        pair=HudPair(primary,loot)
        pair.close()
        primary.close.assert_called_once()
        loot.close.assert_called_once()

    def test_hide_and_cancel_attempt_all_panels_on_failure(self):
        for operation in ('hide','cancel_placement'):
            for index in range(6):
                pair,panels=self.pair()
                error=RuntimeError(operation)
                getattr(panels[index],operation).side_effect=error
                with patch('hud_pair.diagnostic'):
                    with self.assertRaises(RuntimeError) as caught:getattr(pair,operation)()
                self.assertIs(caught.exception,error)
                for panel in panels:getattr(panel,operation).assert_called_once()

    def test_inactive_panel_failure_still_hides_every_disabled_peer(self):
        pair,panels=self.pair()
        pair.config=dict(show_xp=False,show_loot=False,show_vitals=False,vital_style='Globes',enabled=[])
        error=RuntimeError('cancel fault')
        panels[4].cancel_placement.side_effect=error
        panels[0].hide.side_effect=RuntimeError('hide fault')
        with patch('hud_pair.diagnostic'):
            with self.assertRaisesRegex(RuntimeError,'hide fault'):
                pair.update(Mock(),None,None,False)
        for panel in panels:
            panel.hide.assert_called_once()
            panel.update.assert_not_called()
        for panel in panels[4:]:panel.cancel_placement.assert_called_once()
