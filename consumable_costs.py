"""Manual Adena cost per observed consumable activation, with session snapshots."""
from decimal import Decimal
import re,csv
from collections import Counter
from pathlib import Path
from preferences import read_preferences,write_preference

def canonical_shot_name(name):
    """Accept observed grade punctuation without guessing damaged letters."""
    # Exact punctuation in the 0.63.48 client: the ordinary Spiritshot
    # has a hyphen within No-Grade; the Blessed form uses a dash separator.
    # Keep both names distinct, and do not infer damaged grade letters.
    observed=re.fullmatch(r'(Spiritshot)\s*:\s*No\s*-\s*Grade|(Blessed\s+Spiritshot)\s+-\s+No\s+Grade',name.strip(),re.I)
    if observed:
        return 'Spiritshot: No Grade' if observed[1] else 'Blessed Spiritshot: No Grade'
    m=re.fullmatch(r'(Blessed\s+)?(Soulshot|Spiritshot)\s*:\s*(?:(No)\s+Grade|([DCSBA])(?:\s*-\s*|\s+)Grade)',name.strip(),re.I)
    if not m:return None
    prefix='Blessed ' if m[1] else ''
    grade='No' if m[3] else m[4].upper()
    return f'{prefix}{m[2].capitalize()}: {grade} Grade'

def key(name):
    return ' '.join((canonical_shot_name(name) or name).split()).casefold()

def price(value):
    value=str(value).strip()
    if not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,4})?',value):
        raise ValueError('Enter a non-negative Adena cost (up to four decimal places), or leave blank to remove it.')
    return format(Decimal(value).normalize(),'f')

def activation_price(value):
    """Accept a total per activation, or explicit per-unit price × unit count.

    Stored values remain total Adena per activation. Only interactive cost
    entry uses this parser; old session snapshots and CSV schema are unchanged.
    """
    value=str(value).strip()
    expression=re.fullmatch(r'([0-9]{1,12}(?:\.[0-9]{1,4})?)\s*[xX×*]\s*([0-9]{1,4})',value)
    if expression is None:return price(value)
    count=int(expression[2])
    if not 1<=count<=9999:raise ValueError('Units per activation must be a positive whole number (1–9999).')
    total=Decimal(price(expression[1]))*count
    return price(format(total,'f'))


def clean_prices(value):
    result={}
    if isinstance(value,dict):
        for name,cost in value.items():
            if not isinstance(name,str) or not key(name):continue
            try:result[key(name)]=price(cost)
            except ValueError:continue
    return result

def load_prices(path=None):
    return clean_prices(read_preferences(path).get('consumable_prices',{}))

def save_prices(prices,path=None):
    write_preference('consumable_prices',clean_prices(prices),path)

class BatchPrices:
    """Bound exact name/price lookups to one unchanged canonical price map."""
    LIMIT=256

    def __init__(self,prices):
        self.prices=prices
        self.cache={}

    def get(self,item):
        cached=self.cache.get(item)
        if cached is not None:return cached
        k=key(item)
        result=(k,Decimal(self.prices[k]) if k in self.prices else None)
        if len(self.cache)<self.LIMIT:self.cache[item]=result
        return result


def accumulate_cost(rows,prices,events,*,lookup=None):
    # A live accumulator may reuse the bounded lookup for its unchanged
    # price snapshot. Archive reports still get an independent lookup.
    if lookup is None or lookup.prices is not prices:lookup=BatchPrices(prices)
    for _,typ,_,item,qty,_,_ in events:
        if typ!='consumable' or qty is None or qty<=0:continue
        k,unit=lookup.get(item)
        row=rows.get(k)
        if row is None:
            row=rows[k]=dict(item=item,uses=0,priced=0,unpriced=0,cost=Decimal(0),prices=set())
        row['uses']+=qty
        if unit is not None:
            row['priced']+=qty;row['cost']+=unit*qty;row['prices'].add(unit)
        else:row['unpriced']+=qty

def summarize_cost(rows):
    out=sorted((dict(r,prices=set(r['prices'])) for r in rows.values()),key=lambda r:r['item'].casefold())
    return dict(rows=out,cost=sum((r['cost'] for r in out),Decimal(0)),unpriced=sum(r['unpriced'] for r in out))

def cost_report(parts):
    """Price each original independently. Missing price is not a zero price."""
    rows={}
    for part in parts:
        accumulate_cost(rows,clean_prices(part.get('consumable_prices',{})),part.get('events',[]))
    return summarize_cost(rows)

def money(value):
    return format(value,',.4f').rstrip('0').rstrip('.') if isinstance(value,Decimal) else f'{value:,}'

def cost_summary(report,adena,seconds):
    cost=report['cost']; missing=report['unpriced']
    hourly=f'{cost*Decimal(3600)/Decimal(str(seconds)):,.0f}' if seconds>0 else '—'
    net=Decimal(adena)-cost
    net_hr=f'{net*Decimal(3600)/Decimal(str(seconds)):,.0f}' if seconds>0 else '—'
    return f'Known consumable cost: {money(cost)} Adena ({hourly}/h)  |  Adena after known costs: {money(net)} ({net_hr}/h)'+(f'  |  {missing:,} unpriced uses' if missing else '')

def write_cost_csv(path,report):
    with open(path,'w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['consumable','observed_activations','priced_activations','unpriced_activations','adena_per_activation','known_cost_adena'])
        for r in report['rows']:
            w.writerow([r['item'],r['uses'],r['priced'],r['unpriced'],' / '.join(format(x,'f') for x in sorted(r['prices'])),format(r['cost'],'f')])
