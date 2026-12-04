"""Exact per-batch price reuse without changing per-event Decimal arithmetic."""
import unittest
from decimal import Decimal,localcontext
from unittest.mock import patch
from consumable_costs import BatchPrices,accumulate_cost,summarize_cost,key
from loot_values import accumulate_loot,summarize_loot

def event(typ,item,qty,who='You',raw='fixture'):
    return ('t',typ,who,item,qty,0,raw)

class MonetaryReportEfficiencyTests(unittest.TestCase):
    def test_repeated_cost_aliases_reuse_lookup_without_combining_arithmetic(self):
        events=[event('consumable','Soulshot: D-Grade',12345),
                event('consumable','Soulshot: D Grade',1),
                event('consumable','Potion',2)]*100
        rows={}
        with localcontext() as ctx:
            ctx.prec=6
            expected=Decimal(0)
            for e in events:
                if e[3]!='Potion':expected+=Decimal('1.2345')*e[4]
            with patch('consumable_costs.key',wraps=key) as normalize:
                accumulate_cost(rows,{'soulshot: d grade':'1.2345'},events)
                self.assertEqual(normalize.call_count,3)
            result=summarize_cost(rows)
            self.assertEqual(result['cost'],expected)
            self.assertEqual(result['unpriced'],200)
            self.assertEqual(rows['soulshot: d grade']['item'],'Soulshot: D-Grade')

    def test_loot_reuses_prices_across_recipients_but_not_across_originals(self):
        rows={}
        events=[event('item','Ore',2),event('item','Ore',3,'Alice'),
                event('item','Stem',1),event('item','Stem',0)]*100
        with patch('consumable_costs.key',wraps=key) as normalize:
            accumulate_loot(rows,{'ore':'0','stem':'1.25'},events)
            self.assertEqual(normalize.call_count,2)
            accumulate_loot(rows,{'ore':'2.5'},events)
            self.assertEqual(normalize.call_count,4)
        report=summarize_loot(rows)
        self.assertEqual(report['value'],Decimal('625'))
        self.assertEqual(report['party_value'],Decimal('750'))
        self.assertEqual(report['unpriced'],100)
        self.assertEqual(rows['You','Ore']['prices'],{Decimal(0),Decimal('2.5')})
        self.assertEqual(rows['You','Ore']['priced'],400)

    def test_lookup_cache_has_fixed_bound_and_keeps_missing_distinct_from_zero(self):
        lookup=BatchPrices({'free':'0'})
        self.assertEqual(lookup.get('free'),('free',Decimal(0)))
        for i in range(600):
            item='item '+str(i)
            self.assertEqual(lookup.get(item),(item,None))
        self.assertEqual(len(lookup.cache),BatchPrices.LIMIT)
        self.assertEqual(lookup.get('free'),('free',Decimal(0)))
