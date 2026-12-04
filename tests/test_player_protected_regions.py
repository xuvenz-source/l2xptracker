"""HUD protection uses one live binding check without stale region reuse."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from player_ui import PlayerStatus
from leveling import binding_for

class PlayerProtectedRegionTests(unittest.TestCase):
    def test_bound_regions_and_vitals_preserve_order_and_track_changes(self):
        player=PlayerStatus.__new__(PlayerStatus)
        target=SimpleNamespace(title='Game',window_class='GameWindow',width=800,height=600)
        player.app=SimpleNamespace(target=target)
        level={'left':4,'top':4,'width':20,'height':16}
        percent={'left':50,'top':4,'width':80,'height':16}
        frame={'left':2,'top':2,'width':200,'height':60}
        player.config={'binding':binding_for(target),'regions':{'level':level,'percent':percent},'vitals':{'frame':frame}}
        with patch('player_ui.binding_for',wraps=binding_for) as bound:
            self.assertEqual(player.protected_all(),(level,percent,frame))
            bound.assert_called_once_with(target)
            bound.reset_mock()
            self.assertEqual(player.protected(),(level,percent))
            bound.assert_called_once_with(target)
            target.width=1024
            self.assertEqual(player.protected_all(),())
            player.config['binding']=binding_for(target)
            player.config['vitals']=None
            self.assertEqual(player.protected_all(),(level,percent))
            player.config['regions']={}
            self.assertEqual(player.protected_all(),())
            player.config['vitals']={'frame':frame}
            self.assertEqual(player.protected_all(),(frame,))
            player.app.target=None
            bound.reset_mock()
            self.assertEqual(player.protected_all(),())
            bound.assert_not_called()
