"""Display-only drop forecasts reuse exact effective rates."""
import unittest
from collections import Counter
from decimal import localcontext
from unittest.mock import patch
from monster_library import OverviewForecastCache,forecasts,empty
from drop_targets import wait_for_probability

class ForecastRateEfficiencyTests(unittest.TestCase):
    def library(self):
        lib=empty()
        lib['active']=['a','b']
        for k,rate in (('a',''),('b','120')):
            lib['profiles'][k]=dict(drop=dict(monster=k,rate=rate,selected=[0,1],rows=[
                dict(name='Stem',group='50',chance='20',group_id='1'),
                dict(name='Coal',group='20',chance='30',group_id='2')]))
        return lib

    def test_repeated_paused_forecasts_avoid_wait_calculation_and_return_fresh_lists(self):
        lib=self.library();cache=OverviewForecastCache();counts=Counter(a=10,b=20)
        expected=forecasts(lib,counts,300)
        with patch('monster_library.wait_for_probability',wraps=wait_for_probability) as wait:
            first=cache.get(lib,counts,300)
            self.assertEqual(first,expected)
            calls=wait.call_count
            self.assertEqual(calls,6)
            first.clear()
            for _ in range(50):self.assertEqual(cache.get(lib,counts,300),expected)
            self.assertEqual(wait.call_count,calls)
            # Both rates stay identical despite changes to clock and counts.
            counts.update(a=10,b=1)
            self.assertEqual(cache.get(lib,counts,600),forecasts(lib,counts,600))
            self.assertEqual(wait.call_count,calls)

    def test_changed_rates_probabilities_roster_and_decimal_context_refresh(self):
        lib=self.library();cache=OverviewForecastCache();counts=Counter(a=10,b=20)
        with patch('monster_library.wait_for_probability',wraps=wait_for_probability) as wait:
            def check(seconds):
                before=wait.call_count
                self.assertEqual(cache.get(lib,counts,seconds),forecasts(lib,counts,seconds))
                self.assertGreater(wait.call_count,before)
            check(29)
            check(30)
            check(300)
            counts['a']+=1;check(300)
            lib['profiles']['b']['drop']['rate']='60';check(300)
            lib['profiles']['a']['drop']['rows'][0]['chance']='25';check(300)
            lib['active'].reverse();check(300)
            with localcontext() as ctx:
                ctx.prec=18;check(300)
                before=wait.call_count
                self.assertEqual(cache.get(lib,counts,300),forecasts(lib,counts,300))
                self.assertEqual(wait.call_count,before)

    def test_unknown_groups_and_empty_library_preserve_output(self):
        lib=self.library()
        lib['profiles']['a']['drop']['rows'][0].pop('group_id')
        cache=OverviewForecastCache();counts=Counter()
        for seconds in (0,30,300):
            self.assertEqual(cache.get(lib,counts,seconds),forecasts(lib,counts,seconds))
        self.assertIn(('a · Any selected','Verify groups'),cache.get(lib,counts,300))
        lib['active'].clear()
        self.assertEqual(cache.get(lib,counts,300),[])
        self.assertEqual(cache.get(lib,counts,301),[])
