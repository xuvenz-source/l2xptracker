"""Dashboard text memoization never changes the underlying reports."""
import unittest
from decimal import Decimal,localcontext,ROUND_DOWN,ROUND_UP
from unittest.mock import patch
from consumable_costs import cost_summary
from loot_values import loot_summary
from prestige_dashboard import DashboardSummaryCache

class DashboardSummaryCacheTests(unittest.TestCase):
    def test_cost_reuses_exact_inputs_and_reformats_each_changed_field(self):
        cache=DashboardSummaryCache()
        report={'cost':Decimal('1.2500'),'unpriced':0}
        adena=100;seconds=360.
        with patch('consumable_costs.cost_summary',wraps=cost_summary) as format_cost:
            expected=cost_summary(report,adena,seconds)
            self.assertEqual(cache.cost(report,adena,seconds),expected)
            self.assertEqual(cache.cost(dict(report),adena,seconds),expected)
            format_cost.assert_called_once()
            for field,value in (('cost',Decimal('1.2501')),('unpriced',2)):
                report[field]=value
                self.assertEqual(cache.cost(report,adena,seconds),cost_summary(report,adena,seconds))
            self.assertEqual(cache.cost(report,101,seconds),cost_summary(report,101,seconds))
            self.assertEqual(cache.cost(report,101,0.),cost_summary(report,101,0.))
            self.assertEqual(format_cost.call_count,5)

    def test_loot_each_display_field_invalidates_and_unrelated_rows_do_not(self):
        cache=DashboardSummaryCache()
        report=dict(value=Decimal('12.50'),unpriced=0,party_value=Decimal(0),
                    party_unpriced=0,swept_qty=0,party_swept_qty=0,rows=[])
        seconds=60.
        with patch('loot_values.loot_summary',wraps=loot_summary) as formatter:
            self.assertEqual(cache.loot(report,seconds),loot_summary(report,seconds))
            report['rows'].append({'item':'ignored by summary'})
            self.assertEqual(cache.loot(report,seconds),loot_summary(report,seconds))
            formatter.assert_called_once()
            for field,value in (('value',Decimal('13.50')),('unpriced',1),
                                ('party_value',Decimal('25')),('party_unpriced',2),
                                ('swept_qty',3),('party_swept_qty',4)):
                report[field]=value
                self.assertEqual(cache.loot(report,seconds),loot_summary(report,seconds))
            self.assertEqual(cache.loot(report,120.),loot_summary(report,120.))
            self.assertEqual(formatter.call_count,8)

    def test_decimal_policy_change_and_failure_do_not_poison_cache(self):
        cache=DashboardSummaryCache()
        report=dict(cost=Decimal('1.125'),unpriced=0)
        with localcontext() as ctx,patch('consumable_costs.cost_summary',wraps=cost_summary) as formatter:
            ctx.rounding=ROUND_DOWN
            down=cache.cost(report,10,3600.)
            ctx.rounding=ROUND_UP
            up=cache.cost(report,10,3600.)
            self.assertNotEqual(down,up)
            self.assertEqual(up,cost_summary(report,10,3600.))
            formatter.assert_called()
            formatter.side_effect=RuntimeError('format failed')
            with self.assertRaises(RuntimeError):cache.cost(report,11,3600.)
            formatter.side_effect=None
            self.assertEqual(cache.cost(report,11,3600.),cost_summary(report,11,3600.))
