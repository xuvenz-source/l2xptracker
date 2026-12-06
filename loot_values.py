"""Manual per-unit sale estimates. Never add estimates to observed cash totals."""
from decimal import Decimal
import csv
from consumable_costs import BatchPrices,clean_prices,money
from preferences import read_preferences,write_preference
from sweeper import claim as sweep_claim

def load_loot_prices(path=None):
    return clean_prices(read_preferences(path).get('loot_prices',{}))

def save_loot_prices(prices,path=None):
    write_preference('loot_prices',clean_prices(prices),path)

def accumulate_loot(rows,prices,events,*,lookup=None):
    # A live accumulator may reuse the bounded lookup for its unchanged
    # price snapshot. Archive reports still get an independent lookup.
    if lookup is None or lookup.prices is not prices:lookup=BatchPrices(prices)
    for _,typ,who,item,qty,_,raw in events:
        if typ!='item' or qty is None or qty<=0:continue
        row_key=(who,item)
        r=rows.get(row_key)
        if r is None:
            r=rows[row_key]=dict(who=who,item=item,qty=0,priced=0,unpriced=0,value=Decimal(0),prices=set())
        r['qty']+=qty
        swept=(isinstance(raw,str) and 'sweeper' in raw.casefold()
               and sweep_claim(raw)==('item',who,item,qty,0))
        if swept:r['swept_qty']=r.get('swept_qty',0)+qty
        _,unit=lookup.get(item)
        if unit is not None:
            r['priced']+=qty;r['value']+=unit*qty;r['prices'].add(unit)
            if swept:r['swept_value']=r.get('swept_value',Decimal(0))+unit*qty
        else:r['unpriced']+=qty

def summarize_loot(rows):
    out=sorted((dict(r,prices=set(r['prices'])) for r in rows.values()),key=lambda r:(r['who'].casefold(),r['item'].casefold()))
    personal=[r for r in out if r['who'].casefold()=='you']
    party=[r for r in out if r['who'].casefold()!='you']
    report=dict(rows=out,value=sum((r['value'] for r in personal),Decimal(0)),
                unpriced=sum(r['unpriced'] for r in personal),
                party_value=sum((r['value'] for r in party),Decimal(0)),
                party_unpriced=sum(r['unpriced'] for r in party))
    # Calculate the optional breakdown on report changes, not each UI tick.
    swept=sum(r.get('swept_qty',0) for r in personal)
    party_swept=sum(r.get('swept_qty',0) for r in party)
    if swept or party_swept:
        report.update(swept_qty=swept,party_swept_qty=party_swept,
                      swept_value=sum((r.get('swept_value',Decimal(0)) for r in personal),Decimal(0)),
                      party_swept_value=sum((r.get('swept_value',Decimal(0)) for r in party),Decimal(0)))
    return report

def loot_report(parts):
    rows={}
    for part in parts:
        accumulate_loot(rows,clean_prices(part.get('loot_prices',{})),part.get('events',[]))
    return summarize_loot(rows)

def unit_label(row):
    if not row['prices']:return 'Not set'
    return money(next(iter(row['prices']))) if len(row['prices'])==1 else 'Mixed'

def loot_summary(report,seconds):
    value=report['value']
    hourly=f'{value*3600/Decimal(str(seconds)):,.0f}' if seconds>0 else '—'
    swept=report.get('swept_qty',0);party_swept=report.get('party_swept_qty',0)
    return f"Personal estimated loot value: {money(value)} Adena ({hourly}/h)"+(f"  |  {report['unpriced']:,} unpriced items" if report['unpriced'] else '')+(f"  |  Other players: {money(report['party_value'])} estimated" if report['party_value'] or report['party_unpriced'] else '')+(f"  |  Swept: {swept:,} personal / {party_swept:,} other" if swept or party_swept else '')

def write_loot_csv(path,report):
    with open(path,'w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['player','item','quantity','priced_quantity','unpriced_quantity','adena_per_unit','estimated_sale_value'])
        for r in report['rows']:
            w.writerow([r['who'],r['item'],r['qty'],r['priced'],r['unpriced'],' / '.join(format(x,'f') for x in sorted(r['prices'])),format(r['value'],'f')])
