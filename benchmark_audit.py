"""Synthetic combined audit benchmark; no gameplay, capture or user data."""
import argparse
import json
import tempfile
from pathlib import Path
from time import perf_counter
from benchmark_live_statistics import event
from history import Archive,count_kills
from party import report
from consumable_costs import cost_report
from loot_values import loot_report
from live_statistics import LiveStatistics
from monster_library import LiveMonsterCounts,sync,counts
from review import ReviewQueue,ReviewGroups


def run(size=50000,batches=20):
    events=[event(i) for i in range(size)]
    periods=[dict(at='',seconds=0,members=['Alice'])]
    prices={'shot':'0.125'}
    loot={'ore':'3.75'}
    timeline=[dict(at='',context=dict(level=20,normal=True,candidates=[
        dict(id='wolf',name='Wolf',pairs=[[100,5]])],default=None))]
    records={};reference_records={}
    live=LiveStatistics();monsters=LiveMonsterCounts()
    live.update(events,prices,loot,periods)
    monsters.update(events,records,timeline,True)
    sync(events,reference_records,timeline)
    q=ReviewQueue()
    for i in range(1000):q.add(str(i),'synthetic',category='xp')
    cache=ReviewGroups();classified=0
    def classify(r):
        nonlocal classified
        classified+=1
        return r.category
    cache.groups(q,classify);classified=0
    full=incremental=0
    for i in range(batches):
        events.extend(event(size+i*5+j) for j in range(5))
        q.add(str(i),'synthetic',category='adena')
        part=dict(events=events,seconds=3600+i,party_periods=periods,
                  consumable_prices=prices,loot_prices=loot)
        start=perf_counter()
        sync(events,reference_records,timeline)
        expected=(count_kills(events),cost_report([part]),loot_report([part]),
                  report([part]),counts(events,reference_records),
                  {k:r.category for k,r in q.pending.items()})
        full+=perf_counter()-start
        start=perf_counter()
        live.update(events,prices,loot,periods)
        actual=(live.kills,live.cost,live.loot,live.party_report(periods,part['seconds']),
                monsters.update(events,records,timeline,True),cache.groups(q,classify))
        incremental+=perf_counter()-start
        if expected!=actual or records!=reference_records:raise AssertionError('Combined report parity')
    if classified!=batches:raise AssertionError('Unexpected review reclassification')
    with tempfile.TemporaryDirectory() as d:
        archive=Archive(Path(d)/'sessions.sqlite3')
        record=dict(start='2026-01-01T00:00:00',end='2026-01-01T01:00:00',seconds=3600,
                    events=events,raw=[],reviews=[],next_review=1,gaps=0,complete=True,
                    monster_kills=records,monster_contexts=timeline,monster_tracking=True,
                    consumable_prices=prices,loot_prices=loot,party_periods=periods)
        start=perf_counter();archive.save('audit','Synthetic',record)
        checkpoint_ms=(perf_counter()-start)*1000
        before=archive.path.read_bytes()
        start=perf_counter();archive.save('audit','Synthetic',record)
        repeat_ms=(perf_counter()-start)*1000
        if archive.path.read_bytes()!=before:raise AssertionError('Identical checkpoint rewrote archive')
        if not archive.inspect()['ok']:raise AssertionError('Checkpoint integrity')
        if archive.summary('audit')['kills']!=live.kills:raise AssertionError('Checkpoint report parity')
        normal=len(json.dumps(record));compact=len(json.dumps(record,separators=(',',':')))
    return dict(scope='Synthetic reports and separate checkpoint; excludes UI, capture and OCR. Review categories use trivial fixture classifier.',
                initial_events=size,batches=batches,batch_size=5,
                full_mean_ms=round(full*1000/batches,4),incremental_mean_ms=round(incremental*1000/batches,4),
                initial_reviews=1000,new_review_classifications=classified,
                checkpoint_ms=round(checkpoint_ms,4),identical_checkpoint_ms=round(repeat_ms,4),
                standard_json_bytes=normal,compact_json_bytes=compact,identical=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    payload=json.dumps(run(),indent=2)
    print(payload)
    if args.output:args.output.write_text(payload+'\n',encoding='utf-8')
