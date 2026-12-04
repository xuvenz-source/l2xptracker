"""Forecast presentation remains safe for valid extreme probabilities."""
import math,unittest
from decimal import Decimal
from collections import Counter
from drop_targets import (any_selected_probability,wait_for_probability,kill_label,time_label,
                          clean,display,display_kills,combined_wait)
from monster_library import empty,forecasts,OverviewForecastCache,hud_forecasts

class ForecastResilienceTests(unittest.TestCase):
    def test_ordinary_forecasts_preserve_existing_labels(self):
        self.assertEqual(kill_label(Decimal('0.1')),'~10 kills')
        self.assertEqual(kill_label(Decimal(1)),'~1 kill')
        self.assertEqual(time_label(wait_for_probability(Decimal('.1'),120)),'5m')
        self.assertEqual(wait_for_probability(1,120),30.)
        self.assertIsNone(wait_for_probability(Decimal('.1'),'invalid'))
        self.assertEqual(time_label(60),'1m')
        self.assertEqual(time_label(3660),'1h 01m')
        self.assertEqual(time_label(None),'Calc…')

    def test_tiny_probability_does_not_round_to_zero_across_independent_groups(self):
        config=clean(dict(monster='Rare',rate='120',selected=[0,1],rows=[
            dict(name='A',group='100',chance='1e-40',group_id=1),
            dict(name='B',group='100',chance='2e-40',group_id=2)]))
        self.assertEqual(any_selected_probability(config),Decimal('3e-42'))
        self.assertEqual(combined_wait(config,120),'>100 years')
        self.assertEqual(display_kills(config),[('A','>1 billion kills'),('B','>1 billion kills')])

    def test_extreme_values_produce_bounded_labels_and_unknown_rate_stays_unknown(self):
        for value in ('1e-500','1e-999999'):
            p=Decimal(value)
            self.assertEqual(kill_label(p),'>1 billion kills')
            self.assertTrue(math.isinf(wait_for_probability(p,120)))
            self.assertEqual(time_label(wait_for_probability(p,120)), '>100 years')
        for rate in (0,-1,float('nan'),float('inf')):
            self.assertIsNone(wait_for_probability(Decimal('.1'),rate))
        self.assertEqual(time_label(float('nan')),'Calc…')
        self.assertEqual(time_label(float('inf')),'>100 years')

    def test_cached_and_uncached_forecasts_agree_for_rare_drops(self):
        lib=empty()
        lib['active']=['rare']
        lib['profiles']['rare']=dict(name='Rare',drop=clean(dict(monster='Rare',rate='120',selected=[0,1],rows=[
            dict(name='A',group='100',chance='1e-400',group_id=1),
            dict(name='B',group='100',chance='2e-400',group_id=2)])))
        counts=Counter(rare=10)
        cache=OverviewForecastCache()
        self.assertEqual(cache.get(lib,counts,300),forecasts(lib,counts,300))
        self.assertIn(('Rare · Any selected','>100 years'),cache.get(lib,counts,300))
        self.assertIn(('Rare · Any selected','>1 billion kills'),hud_forecasts(lib))

    def test_tiny_positive_override_is_not_treated_as_missing_rate(self):
        from drop_targets import effective_rate
        config=clean(dict(monster='Rare',rate='1e-400',selected=[0,1],rows=[
            dict(name='A',group='100',chance='20',group_id=1),
            dict(name='B',group='100',chance='30',group_id=2)]))
        rate,rows=display(config,0,0)
        self.assertEqual(rate,Decimal('1e-400'))
        self.assertEqual(rows,[('A','>100 years'),('B','>100 years')])
        self.assertEqual(combined_wait(config,rate),'>100 years')
        lib=empty();lib['active']=['rare']
        lib['profiles']['rare']=dict(name='Rare',drop=config)
        self.assertEqual(OverviewForecastCache().get(lib,Counter(),0),forecasts(lib,Counter(),0))
        self.assertEqual(effective_rate('120',0,0),120.)
        self.assertEqual(effective_rate('',0,0),0)
        self.assertEqual(effective_rate('',10,300),120.)

    def test_confirmed_probability_label_distinguishes_rare_drops_from_zero(self):
        from drop_targets import chance_label
        self.assertEqual(chance_label(dict(group='100',chance='12.5')),'12.500000%')
        self.assertEqual(chance_label(dict(group='100',chance='0.0000001')),'<0.000001%')
        self.assertEqual(chance_label(dict(group='100',chance='0.000001')),'0.000001%')
        self.assertEqual(chance_label(dict(group='1',chance='1e-400')),'<0.000001%')
