"""Regression coverage for automatic next-level forecasts after frame calibration."""
import queue
import time
import unittest
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from unittest.mock import Mock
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
