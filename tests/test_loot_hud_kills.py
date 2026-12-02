"""Adena/Loot HUD forecasts count expected kills, not session time."""
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from drop_targets import kill_label,display_kills,any_selected_probability
from monster_library import profile,empty,hud_forecasts,forecasts
from hud_pair import HudPair
from tracker import App

def library():
    lib=empty()
    for name,level in [('Pincher',16),('Wolf',20)]:
        drop=dict(monster=name,rows=[
            dict(name='Iron Ore',group='20',chance='25',group_id=1),
            dict(name='Coal',group='20',chance='50',group_id=1),
            dict(name='Recipe: Sword',group='10',chance='10',group_id=2),
        ],selected=[0,1,2],rate='')
        p=profile(drop,level,100,5)
        lib['profiles'][p['id']]=p
        lib['active'].append(p['id'])
    return lib

class LootHudKillsTests(unittest.TestCase):
    def test_probability_rounding_and_rare_drops(self):
        self.assertEqual(kill_label(Decimal(1)),'~1 kill')
        self.assertEqual(kill_label(Decimal('.05')),'~20 kills')
        self.assertEqual(kill_label(Decimal('.3')),'~4 kills')
        self.assertEqual(kill_label(Decimal('.000001')),'~1,000,000 kills')
        self.assertEqual(kill_label(None),'Verify groups')
        self.assertEqual(kill_label(Decimal(0)),'—')

    def test_individual_and_combined_forecasts(self):
        lib=library();before=deepcopy(lib)
        rows=hud_forecasts(lib)
        self.assertEqual(rows[:4],[
            ('Pincher · Iron Ore','~20 kills'),
            ('Pincher · Coal','~10 kills'),
            ('Pincher · Recipe: Sword','~100 kills'),
            ('Pincher · Any selected','~7 kills')])
        self.assertEqual(rows[4][0],'Wolf · Iron Ore')
        self.assertEqual(lib,before)
        # Estimates do not depend on the configured kills/hour override.
        lib['profiles']['pincher|16']['drop']['rate']='1234'
        self.assertEqual(hud_forecasts(lib),rows)

    def test_missing_group_identity_is_not_guessed(self):
        lib=library()
        p=lib['profiles']['pincher|16']
        p['drop']['rows'][0].pop('group_id')
        self.assertEqual(hud_forecasts(lib)[3],('Pincher · Any selected','Verify groups'))
        p['drop']['selected']=[0]
        self.assertEqual(hud_forecasts(lib)[0],('Pincher · Iron Ore','~20 kills'))
        p['drop']['selected']=[]
        self.assertEqual(hud_forecasts(lib)[0][0],'Wolf · Iron Ore')

    def test_actual_app_hud_path_preserves_overview_time_and_profile_levels(self):
        lib=library()
        hud=HudPair(Mock(),Mock())
        hud.loot.hwnd=None
        overview=[(Mock(),Mock()) for _ in range(4)]
        app=SimpleNamespace(drop_config={},monster_library=lib,
            monster_counts_cache=(Counter(),{},0),active_seconds=0,
            hud=hud,overview_drops=overview,drop_summary=Mock())
        App.update_drop_targets(app)
        self.assertEqual(hud.details,hud_forecasts(lib))
        overview[0][0].set.assert_called_once_with('Pincher Lv.16 · Iron Ore')
        overview[0][1].set.assert_called_once_with('Calc…')
        self.assertIn('average waits',app.drop_summary.set.call_args.args[0])
        self.assertEqual(lib['profiles']['pincher|16']['level'],16)
        self.assertEqual(lib['profiles']['pincher|16']['drop']['monster'],'Pincher Lv.16')

    def test_hud_keeps_twelve_target_limit(self):
        lib=library()
        for i in range(5):
            p=profile(dict(monster=f'Monster {i}',rows=[
                dict(name='Ore',group='50',chance='50',group_id=1)],selected=[0],rate=''),20,100,5)
            lib['profiles'][p['id']]=p;lib['active'].append(p['id'])
        hud=HudPair(Mock(),Mock());hud.loot.hwnd=None
        app=SimpleNamespace(drop_config={},monster_library=lib,
            monster_counts_cache=(Counter(),{},0),active_seconds=0,hud=hud)
        App.update_drop_targets(app)
        self.assertEqual(len(hud_forecasts(lib)),13)
        self.assertEqual(hud.details,hud_forecasts(lib)[:12])


    def test_static_hud_forecasts_reused_but_mutations_recomputed(self):
        from monster_library import HudForecastCache
        lib=library();cache=HudForecastCache()
        with patch('monster_library.hud_forecasts',wraps=hud_forecasts) as build:
            expected=cache.get(lib)
            for _ in range(20):self.assertEqual(cache.get(lib),expected)
            build.assert_called_once()
            lib['profiles']['pincher|16']['drop']['rate']='1234'
            self.assertEqual(cache.get(lib),expected)
            build.assert_called_once()
            # A caller cannot change the cached list.
            cache.get(lib).clear()
            self.assertEqual(cache.get(lib),expected)
            lib['profiles']['pincher|16']['drop']['rows'][0]['chance']='30'
            self.assertEqual(cache.get(lib),hud_forecasts(lib))
            self.assertEqual(build.call_count,2)
            lib['profiles']['pincher|16']['drop']['rows'][0].pop('group_id')
            self.assertEqual(cache.get(lib),hud_forecasts(lib))
            self.assertEqual(build.call_count,3)
            lib['active'].reverse()
            self.assertEqual(cache.get(lib),hud_forecasts(lib))
            self.assertEqual(build.call_count,4)
            lib['profiles']['pincher|16']['drop']['selected']=[1]
            self.assertEqual(cache.get(lib),hud_forecasts(lib))
            self.assertEqual(build.call_count,5)

    def test_app_uses_static_cache_without_freezing_overview_waits(self):
        lib=library();hud=HudPair(Mock(),Mock());hud.loot.hwnd=None
        app=SimpleNamespace(drop_config={},monster_library=lib,
            monster_counts_cache=(Counter({'pincher|16':10}),{'pincher|16':'Pincher'},0),active_seconds=30,hud=hud)
        from monster_library import OverviewForecastCache
        app.overview_forecast_cache=OverviewForecastCache()
        with patch('monster_library.hud_forecasts',wraps=hud_forecasts) as static,patch.object(app.overview_forecast_cache,'get',wraps=app.overview_forecast_cache.get) as dynamic:
            App.update_drop_targets(app)
            app.active_seconds=60
            App.update_drop_targets(app)
            static.assert_called_once()
            self.assertEqual(dynamic.call_count,2)
            self.assertEqual(dynamic.call_args.args[2],60)

    def test_overview_probability_cache_preserves_exact_dynamic_waits(self):
        from monster_library import OverviewForecastCache
        from decimal import localcontext
        from drop_targets import chance
        lib=library();cache=OverviewForecastCache()
        counts=Counter({'pincher|16':10,'wolf|20':2})
        with patch('monster_library.chance',wraps=chance) as calculate:
            for seconds in (0,29.9,30,31.5,60,1800):
                self.assertEqual(cache.get(lib,counts,seconds),forecasts(lib,counts,seconds))
            self.assertEqual(calculate.call_count,6)
            counts['pincher|16']+=5
            lib['profiles']['wolf|20']['drop']['rate']='1234'
            self.assertEqual(cache.get(lib,counts,60),forecasts(lib,counts,60))
            self.assertEqual(calculate.call_count,6)
            cache.get(lib,counts,60).clear()
            self.assertEqual(cache.get(lib,counts,60),forecasts(lib,counts,60))
            drop=lib['profiles']['pincher|16']['drop']
            drop['rows'][0]['chance']='30'
            self.assertEqual(cache.get(lib,counts,60),forecasts(lib,counts,60))
            self.assertEqual(calculate.call_count,12)
            drop['rows'][0].pop('group_id')
            self.assertEqual(cache.get(lib,counts,60),forecasts(lib,counts,60))
            self.assertIn(('Pincher Lv.16 · Any selected','Verify groups'),cache.get(lib,counts,60))
            drop['selected']=[1,1,2]
            self.assertEqual(cache.get(lib,counts,60),forecasts(lib,counts,60))
            drop['monster']='Renamed Lv.16'
            lib['active'].reverse()
            self.assertEqual(cache.get(lib,counts,60),forecasts(lib,counts,60))
            with localcontext() as ctx:
                ctx.prec=8
                self.assertEqual(cache.get(lib,counts,60),forecasts(lib,counts,60))
            self.assertEqual(cache.get(lib,counts,60),forecasts(lib,counts,60))
