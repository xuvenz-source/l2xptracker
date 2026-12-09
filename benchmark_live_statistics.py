"""Synthetic single-session report benchmark; excludes capture, Tk and disk."""
import argparse
import json
import time
from pathlib import Path
from history import count_kills
from party import report
from consumable_costs import cost_report
from loot_values import loot_report
from live_statistics import LiveStatistics


def event(i):
    ts='2026-01-01T00:01:00'
    row=(('xp','You','XP / SP',100,5),('adena','You','Adena',50,0),
         ('item','You','Ore',2,0),('consumable','You','Shot',1,0),
         ('adena','Alice','Adena',50,0))[i%5]
    return (ts,*row,'synthetic')


def roster_refresh_benchmark(repetitions=400):
    """Compare live memoized normalization with independent report calls."""
    from statistics import median
    from party import PartyRewards,RosterMemo,summarize_rewards
    results=[]
    for count in (1,16,64):
        periods=[dict(at=f'{i:03}',seconds=i*60,members=['Alice','Bob'] if i%2==0 else ['Carol','Dave']) for i in range(count)]
        rewards=PartyRewards(periods)
        rewards.add([(p['at'],'adena','You','Adena',100,0,'') for p in periods])
        times=[count*60+i*.25 for i in range(repetitions)]
        memo=RosterMemo()
        def previous(t):return summarize_rewards([(periods,t,rewards)])
        def current(t):return summarize_rewards([(periods,t,rewards)],roster_memo=memo)
        assert [previous(t) for t in times]==[current(t) for t in times]
        samples=[[],[]];fns=(previous,current)
        for i in range(5):
            for j in ((0,1) if i%2==0 else (1,0)):
                start=time.perf_counter()
                for t in times:fns[j](t)
                samples[j].append((time.perf_counter()-start)*1000000/repetitions)
        before,after=map(median,samples)
        results.append(dict(periods=count,refreshes=repetitions,uncached_us=round(before,3),
                            memoized_us=round(after,3),identical=True))
    return results


def run(sizes=(1000,10000,50000),batches=20,batch_size=5):
    results=[]
    periods=[dict(at='',seconds=0,members=['Alice'])]
    prices={'shot':'0.125'}
    loot_prices={'ore':'3.75'}
    for size in sizes:
        events=[event(i) for i in range(size)]
        live=LiveStatistics()
        live.update(events,prices,loot_prices,periods)
        full_ms=incremental_ms=timer_full_ms=timer_incremental_ms=0
        for step in range(batches):
            events.extend(event(size+step*batch_size+i) for i in range(batch_size))
            seconds=3600+step+.25
            part=dict(events=events,seconds=seconds,party_periods=periods,
                      consumable_prices=prices,loot_prices=loot_prices)
            start=time.perf_counter()
            expected=(count_kills(events),cost_report([part]),loot_report([part]),report([part]))
            full_ms+=(time.perf_counter()-start)*1000
            start=time.perf_counter()
            live.update(events,prices,loot_prices,periods)
            actual=(live.kills,live.cost,live.loot,live.party_report(periods,seconds))
            incremental_ms+=(time.perf_counter()-start)*1000
            if expected!=actual:raise AssertionError(('batch parity',size,step))
            part['seconds']=seconds+1
            start=time.perf_counter()
            expected=report([part])
            timer_full_ms+=(time.perf_counter()-start)*1000
            start=time.perf_counter()
            actual=live.party_report(periods,seconds+1)
            timer_incremental_ms+=(time.perf_counter()-start)*1000
            if expected!=actual:raise AssertionError(('timer parity',size,step))
        results.append(dict(initial_events=size,batches=batches,batch_size=batch_size,
                            full_mean_ms=round(full_ms/batches,4),
                            incremental_mean_ms=round(incremental_ms/batches,4),
                            party_timer_full_mean_ms=round(timer_full_ms/batches,4),
                            party_timer_incremental_mean_ms=round(timer_incremental_ms/batches,4),
                            identical=True))
    return dict(scope=__doc__,results=results,roster_refresh=roster_refresh_benchmark())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    payload=json.dumps(run(),indent=2)
    print(payload)
    if args.output:args.output.write_text(payload+'\n',encoding='utf-8')
