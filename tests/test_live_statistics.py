import unittest
from unittest.mock import patch
from decimal import Decimal
from live_statistics import LiveStatistics
from history import count_kills
from party import report, PartyRewards
from consumable_costs import cost_report
from loot_values import loot_report


def event(typ,who,item,q,sp=0,ts='2026-01-01T00:01:00'):
    return (ts,typ,who,item,q,sp,'fixture')


class LiveStatisticsTests(unittest.TestCase):
    def setUp(self):
        self.stats=LiveStatistics()
        self.events=[]
        self.costs={'shot':'0.125'}
        self.prices={'ore':'3.75'}
        self.periods=[dict(at='',seconds=0,members=['Alice'])]
        self.seconds=60.5

    def compare(self):
        self.stats.update(self.events,self.costs,self.prices,self.periods)
        part=dict(events=self.events,seconds=self.seconds,party_periods=self.periods,
                  consumable_prices=self.costs,loot_prices=self.prices)
        self.assertEqual(self.stats.kills,count_kills(self.events))
        self.assertEqual(self.stats.cost,cost_report([part]))
        self.assertEqual(self.stats.loot,loot_report([part]))
        self.assertEqual(self.stats.party_report(self.periods,self.seconds),report([part]))

    def test_append_and_unchanged_timer(self):
        batch=[event('xp','You','XP / SP',None,9),
               event('xp','You','XP / SP',10,None),
               event('xp','Alice','XP / SP',20,10),
               event('consumable','You','Shot',3),
               event('consumable','You','shot',4),
               event('consumable','You','Potion',2),
               event('item','You','Ore',3),
               event('item','Alice','Ore',2),
               event('item','You','Unknown',1),
               event('adena','You','Adena',120),
               event('adena','alice','Adena',80),
               event('item','You','Ore',0)]
        self.compare()
        for row in batch:
            self.events.append(row)
            self.compare()
        self.assertEqual(self.stats.kills,2)
        self.assertEqual(self.stats.cost['cost'],Decimal('0.875'))
        self.assertEqual(self.stats.loot['value'],Decimal('11.25'))
        self.assertEqual(self.stats.loot['party_value'],Decimal('7.50'))
        self.assertEqual(self.stats.party_report(self.periods,self.seconds)['estimated_party'],240)
        with patch.object(PartyRewards,'add',side_effect=AssertionError('timer rescanned party rewards')),patch('live_statistics.accumulate_cost',side_effect=AssertionError('timer rescanned costs')),patch('live_statistics.accumulate_loot',side_effect=AssertionError('timer rescanned loot')):
            self.stats.update(self.events,self.costs,self.prices,self.periods)
            result=self.stats.party_report(self.periods,120.25)
        self.assertEqual(result['seconds'],120.25)

    def test_late_reward_roster_change_and_repricing(self):
        self.events.extend([event('adena','You','Adena',100),
                            event('item','You','Ore',2),
                            event('consumable','You','Shot',2)])
        self.compare()
        self.periods.append(dict(at='2026-01-01T00:02:00',seconds=80,members=['Bob','Carol']))
        self.seconds=150.5
        self.events.extend([event('adena','You','Adena',200,ts='2026-01-01T00:03:00'),
                            event('adena','You','Adena',50,ts='2026-01-01T00:01:30')])
        self.compare()
        self.assertEqual(self.stats.party_report(self.periods,self.seconds)['estimated_party'],900)
        old=self.stats.loot
        self.prices['ore']='5'
        self.costs.clear()
        self.compare()
        self.assertEqual(old['value'],Decimal('7.50'))
        self.assertEqual(self.stats.loot['value'],Decimal('10'))
        self.assertEqual(self.stats.cost['unpriced'],2)

    def test_replacement_truncation_and_manual_correction(self):
        self.events=[event('xp','You','XP / SP',None,3)]
        self.compare()
        self.events[0]=event('xp','You','XP / SP',5,3)
        self.stats.invalidate()
        self.compare()
        self.events.append(event('adena','You','Adena',100))
        self.compare()
        self.events.pop()
        self.compare()
        self.events=[event('item','You','Ore',9)]
        self.compare()
        self.assertEqual(self.stats.kills,0)
        self.assertEqual(self.stats.loot['value'],Decimal('33.75'))

    def test_new_batch_does_not_rescan_prefix(self):
        self.events=[event('adena','You','Adena',1)]*5000
        self.compare()
        self.events.append(event('xp','You','XP / SP',100,10))
        with patch('live_statistics.count_kills',wraps=count_kills) as kills,patch.object(self.stats.party,'add',wraps=self.stats.party.add) as party:
            self.stats.update(self.events,self.costs,self.prices,self.periods)
            self.assertEqual(len(kills.call_args.args[0]),1)
            self.assertEqual(len(party.call_args.args[0]),1)
        self.compare()

    def test_failed_accumulation_cannot_double_count_on_retry(self):
        self.events=[event('xp','You','XP / SP',100,10)]
        with patch('live_statistics.accumulate_loot',side_effect=RuntimeError('fault')):
            with self.assertRaises(RuntimeError):self.stats.update(self.events,self.costs,self.prices,self.periods)
        self.compare()
        self.assertEqual(self.stats.kills,1)


    def test_idle_ticks_skip_price_normalization_and_kill_count(self):
        from consumable_costs import clean_prices
        self.events=[event('consumable','You','Shot',2),event('item','You','Ore',3)]
        self.compare()
        with patch('live_statistics.clean_prices',wraps=clean_prices) as clean,patch('live_statistics.count_kills',side_effect=AssertionError('idle kill scan')):
            for _ in range(20):
                self.stats.update(self.events,self.costs,self.prices,self.periods)
            clean.assert_not_called()
            self.costs['shot']='0.5'
            self.stats.update(self.events,self.costs,self.prices,self.periods)
            clean.assert_called_once()
            self.assertEqual(self.stats.cost['cost'],Decimal('1'))
        self.compare()

    def test_ordered_prices_detect_alias_order_mutation_and_nonstring_inputs(self):
        from live_statistics import PriceSnapshot
        from consumable_costs import clean_prices
        cache=PriceSnapshot()
        prices={'SHOT':'1','shot':'2'}
        self.assertEqual(cache.get(prices),{'shot':'2'})
        prices['SHOT']=prices.pop('SHOT')
        self.assertEqual(cache.get(prices),{'shot':'1'})
        prices['shot']=3
        self.assertEqual(cache.get(prices),clean_prices(prices))
        prices['SHOT']=4
        self.assertEqual(cache.get(prices),clean_prices(prices))
        self.assertEqual(cache.get(None),{})

    def test_price_snapshot_context_change(self):
        from decimal import localcontext
        from live_statistics import PriceSnapshot
        from consumable_costs import clean_prices
        cache=PriceSnapshot();prices={'shot':'12345.6789'}
        with localcontext() as ctx:
            ctx.prec=16
            self.assertEqual(cache.get(prices),clean_prices(prices))
            ctx.prec=6
            self.assertEqual(cache.get(prices),clean_prices(prices))

    def test_long_session_checkpoint_and_incremental_recovery(self):
        from benchmark_live_statistics import event as synthetic_event
        from history import Archive
        from test_v016 import data
        import tempfile
        from pathlib import Path
        self.events=[synthetic_event(i) for i in range(50000)]
        self.seconds=14400.5
        self.compare()
        self.events.extend(synthetic_event(i) for i in range(50000,50025))
        with patch('live_statistics.count_kills',wraps=count_kills) as scan,patch.object(self.stats.party,'add',wraps=self.stats.party.add) as party:
            self.stats.update(self.events,self.costs,self.prices,self.periods)
            self.assertEqual(len(scan.call_args.args[0]),25)
            self.assertEqual(len(party.call_args.args[0]),25)
        self.compare()
        with tempfile.TemporaryDirectory() as d:
            arc=Archive(Path(d)/'sessions.sqlite3')
            checkpoint=data(self.seconds,0,0)
            checkpoint.update(events=self.events,raw=[],complete=False,party_periods=self.periods,
                              consumable_prices=self.costs,loot_prices=self.prices)
            arc.save('long','Long session',checkpoint)
            folder=arc.create_folder('Farming')
            arc.move_entries(['long'],folder)
            before=arc.organised_records()['long']
            # Force a real SQLite rollback during an update, rather than
            # simulate the whole storage API. Previous checkpoint survives.
            with arc.db() as db:
                db.execute("CREATE TRIGGER reject_checkpoint BEFORE UPDATE ON sessions BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END")
            self.events.append(event('adena','You','Adena',777))
            checkpoint['seconds']+=1
            import sqlite3
            with self.assertRaises(sqlite3.IntegrityError):
                arc.save('long','Ignored name',checkpoint)
            self.assertEqual(arc.organised_records()['long'],before)
            with arc.db() as db:db.execute("DROP TRIGGER reject_checkpoint")
            checkpoint['complete']=True
            arc.save('long','Ignored name',checkpoint)
            after=arc.organised_records()['long']
            self.assertEqual(after['name'],'Long session')
            self.assertEqual(after['folder'],folder)
            self.assertTrue(after['data']['complete'])
            self.assertEqual(len(after['data']['events']),50026)
            self.assertEqual(tuple(after['data']['events'][-1]),self.events[-1])
            self.assertTrue(arc.inspect()['ok'])
        self.compare()

    def test_context_change_rebuilds_monetary_accumulators_even_with_same_prices(self):
        from decimal import localcontext, ROUND_DOWN, ROUND_UP
        self.costs={'shot':'1.23'}
        self.prices={'ore':'1.23'}
        self.events=[event('consumable','You','Shot',12345),
                     event('item','You','Ore',12345)]
        with localcontext() as ctx:
            ctx.prec=16
            self.compare()
            self.assertEqual(self.stats.cost['cost'],Decimal('15184.35'))
            ctx.prec=4
            ctx.rounding=ROUND_DOWN
            self.compare()
            self.assertEqual(self.stats.cost['cost'],Decimal('15180'))
            self.assertEqual(self.stats.loot['value'],Decimal('15180'))
            ctx.rounding=ROUND_UP
            self.compare()
            self.assertEqual(self.stats.cost['cost'],Decimal('15190'))
            self.assertEqual(self.stats.loot['value'],Decimal('15190'))
            self.events.append(event('item','You','Ore',1))
            self.compare()
            ctx.prec=16
            self.compare()
            self.assertEqual(self.stats.loot['value'],Decimal('15185.58'))

    def test_incremental_batches_reuse_price_resolution_and_reset_on_change(self):
        from consumable_costs import key
        self.events=[event('consumable','You','Shot',2),event('item','You','Ore',3)]
        self.compare()
        cost_lookup=self.stats.cost_lookup;loot_lookup=self.stats.loot_lookup
        with patch('consumable_costs.key',wraps=key) as normalize:
            for _ in range(40):
                self.events.extend((event('consumable','You','Shot',1),event('item','You','Ore',1)))
                self.stats.update(self.events,self.costs,self.prices,self.periods)
            normalize.assert_not_called()
        self.assertIs(self.stats.cost_lookup,cost_lookup)
        self.assertIs(self.stats.loot_lookup,loot_lookup)
        self.compare()
        self.costs['shot']='2'
        self.compare()
        self.assertIsNot(self.stats.cost_lookup,cost_lookup)
        self.assertIs(self.stats.loot_lookup,loot_lookup)
        self.stats.invalidate()
        self.compare()
        self.assertIsNot(self.stats.loot_lookup,loot_lookup)

    def test_live_lookup_bounds_and_decimal_context_rebuild(self):
        from decimal import localcontext
        from consumable_costs import BatchPrices
        self.events=[event('item','You','Item '+str(i),1) for i in range(300)]
        with localcontext() as ctx:
            ctx.prec=16
            self.compare()
            lookup=self.stats.loot_lookup
            self.assertEqual(len(lookup.cache),BatchPrices.LIMIT)
            self.events.extend(event('item','You','New '+str(i),1) for i in range(300))
            self.compare()
            self.assertIs(self.stats.loot_lookup,lookup)
            self.assertEqual(len(lookup.cache),BatchPrices.LIMIT)
            ctx.prec=12
            self.compare()
            self.assertIsNot(self.stats.loot_lookup,lookup)

    def test_mismatched_lookup_cannot_supply_stale_archive_price(self):
        from consumable_costs import BatchPrices,accumulate_cost,summarize_cost
        from loot_values import accumulate_loot,summarize_loot
        old=BatchPrices({'shot':'1','ore':'1'})
        old.get('Shot');old.get('Ore')
        rows={}
        accumulate_cost(rows,{'shot':'5'},[event('consumable','You','Shot',2)],lookup=old)
        self.assertEqual(summarize_cost(rows)['cost'],Decimal(10))
        rows={}
        accumulate_loot(rows,{'ore':'7'},[event('item','You','Ore',3)],lookup=old)
        self.assertEqual(summarize_loot(rows)['value'],Decimal(21))

    def test_party_report_normalizes_distinct_rosters_once_across_periods(self):
        from party import roster,report
        periods=[dict(at='',seconds=0,members=['Alice','alice','Bob']),
                 dict(at='2026-01-01T00:02:00',seconds=120,members=['Carol']),
                 dict(at='2026-01-01T00:04:00',seconds=240,members=['Alice','alice','Bob']),
                 dict(at='2026-01-01T00:06:00',seconds=360,members=[])]
        events=[event('adena','You','Adena',100),
                event('adena','You','Adena',200,ts='2026-01-01T00:03:00'),
                event('adena','You','Adena',300,ts='2026-01-01T00:05:00'),
                event('adena','alice','Adena',9),
                event('item','Other','Ore',2)]
        part=dict(party_periods=periods,seconds=400,events=events)
        with patch('party.roster',wraps=roster) as normalize:
            result=report([part,part])
        self.assertEqual([c.args[0] for c in normalize.call_args_list],['Alice,alice,Bob','Carol',''])
        self.assertEqual(result['estimated_party'],3200)
        self.assertEqual(result['seconds'],720)
        self.assertEqual(result['configured_count'],2)
        by_name={r['name']:r for r in result['rows']}
        self.assertEqual(by_name['Alice']['observed'],18)
        self.assertEqual(by_name['Alice']['estimate'],800)
        self.assertEqual(by_name['Alice']['seconds'],480)
        self.assertEqual(result['observed_recipients'][-1]['name'],'Other')
        self.assertEqual(result['observed_recipients'][-1]['items'],4)


    def test_live_rosters_reuse_normalization_across_reports_and_detect_edits(self):
        from party import roster
        self.periods.extend([dict(at='2026-01-01T00:02:00',seconds=120,members=['Bob','alice']),
                             dict(at='2026-01-01T00:04:00',seconds=240,members=['Alice'])])
        self.events=[event('adena','You','Adena',100),
                     event('adena','You','Adena',200,ts='2026-01-01T00:03:00'),
                     event('item','Other','Ore',2)]
        self.stats.update(self.events,self.costs,self.prices,self.periods)
        with patch('party.roster',wraps=roster) as normalize:
            results=[self.stats.party_report(self.periods,t) for t in (0,60.5,120,240.5,360)]
            self.assertEqual([c.args[0] for c in normalize.call_args_list],['Alice','Bob,alice'])
            self.periods[1]['members'][0]='BOB'
            changed=self.stats.party_report(self.periods,360)
            self.assertEqual(normalize.call_args_list[-1].args[0],'BOB,alice')
            self.assertEqual(normalize.call_count,3)
            self.periods[1]['members'][0]='Bob'
            self.assertEqual(self.stats.party_report(self.periods,360),results[-1])
            self.assertEqual(normalize.call_count,3)
        for t,actual in zip((0,60.5,120,240.5,360),results):
            self.assertEqual(actual,report([dict(party_periods=self.periods,seconds=t,events=self.events)]))
        self.assertEqual(changed['estimated_party'],results[-1]['estimated_party'])
        self.assertIn('BOB',[r['name'] for r in changed['rows']])

    def test_roster_memo_bound_failure_and_session_reset(self):
        from party import RosterMemo,roster
        memo=RosterMemo()
        for i in range(memo.LIMIT):memo.get('Member'+str(i))
        first=memo.get('Member0')
        memo.get('NewMember')
        self.assertEqual(len(memo.cache),memo.LIMIT)
        self.assertNotIn('Member1',memo.cache)
        self.assertIs(memo.get('Member0'),first)
        with self.assertRaises(ValueError):memo.get('Bad Name')
        self.assertNotIn('Bad Name',memo.cache)
        self.assertEqual(memo.get('Alice,alice,YOU'),(('Alice','alice'),))
        self.compare()
        previous=self.stats.roster_memo
        self.assertTrue(previous.cache)
        self.stats.invalidate()
        self.assertIsNot(self.stats.roster_memo,previous)
        self.assertFalse(self.stats.roster_memo.cache)
        self.compare()
        previous=self.stats.roster_memo
        self.events=list(self.events)
        self.compare()
        self.assertIsNot(self.stats.roster_memo,previous)

    def test_roster_memo_late_rewards_and_multi_period_summary_parity(self):
        from party import summary_text
        self.periods=[dict(at='',seconds=0,members=['Alice','alice','Bob']),
                      dict(at='2026-01-01T00:02:00',seconds=120,members=[]),
                      dict(at='2026-01-01T00:04:00',seconds=240,members=['Carol'])]
        self.events=[event('adena','You','Adena',100),
                     event('adena','You','Adena',200,ts='2026-01-01T00:05:00'),
                     event('adena','You','Adena',50,ts='2026-01-01T00:03:00'),
                     event('item','Other','Ore',2)]
        self.seconds=360
        self.compare()
        old=self.stats.party_report(self.periods,self.seconds)
        self.assertEqual(old['estimated_party'],700)
        self.assertEqual(old['seconds'],240)
        self.events.append(event('adena','You','Adena',30,ts='2026-01-01T00:01:30'))
        self.compare()
        result=self.stats.party_report(self.periods,self.seconds)
        self.assertEqual(result['estimated_party'],790)
        self.assertEqual(old['estimated_party'],700)
        self.assertEqual(summary_text(result),
                         'Estimated whole-party Adena: 790 (11,850/h); configured party periods only. Assumes equal shares; do not add to observed loot.\nTemporary loot recipients: 1 (observed only; no inferred shares)')
