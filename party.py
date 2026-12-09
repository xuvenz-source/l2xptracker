"""Party roster and reporting. Estimates never become recorded loot events."""
import re
from collections import Counter,OrderedDict
from bisect import bisect_right
from preferences import read_preferences,write_preference

MAX_MEMBERS=11

def roster(text):
    names=[]
    seen={'you'}
    for part in text.split(','):
        name=part.strip()
        if not name: continue
        if not re.fullmatch(r'[\w-]{1,40}',name):
            raise ValueError('Enter character names separated by commas.')
        key=name.casefold()
        if key not in seen:
            seen.add(key); names.append(name)
    if len(names)>MAX_MEMBERS:
        raise ValueError('Enter at most 11 other party members.')
    return names

def saved_names(raw):
    """Normalize a contact library without imposing the active roster limit."""
    names={}
    if isinstance(raw,list):
        for name in raw:
            if isinstance(name,str):
                name=name.strip()
                if name.casefold()!='you' and re.fullmatch(r'[\w-]{1,40}',name):
                    names.setdefault(name.casefold(),name)
    return list(names.values())

def load_party_choices(path=None):
    prefs=read_preferences(path)
    if isinstance(prefs.get('party_contacts'),list):
        return sorted(saved_names(prefs['party_contacts']),key=str.casefold)
    # Migrate names, not whole party presets. Keep old stored presets intact.
    old=prefs.get('party_presets',{})
    names=[name for members in old.values() if isinstance(members,list) for name in members] if isinstance(old,dict) else []
    return sorted(saved_names(names),key=str.casefold)

def load_current_party(path=None):
    raw=read_preferences(path).get('current_party',[])
    return saved_names(raw)[:MAX_MEMBERS]

def remember_party(members,path=None):
    members=roster(','.join(members))
    choices=sorted(saved_names(members+load_party_choices(path)),key=str.casefold)
    # One atomic write for both values, using a single preference record.
    from preferences import write_preferences
    write_preferences({'party_contacts':choices,'current_party':members},path)
    return choices

def remember_contact(name,path=None):
    """Explicitly save one contact, without changing the active/next roster."""
    if not isinstance(name,str) or not re.fullmatch(r'[\w-]{1,40}',name):raise ValueError('Choose one valid character name.')
    names=roster(name)
    if len(names)!=1:raise ValueError('Choose one valid character name.')
    choices=sorted(saved_names(load_party_choices(path)+names),key=str.casefold)
    write_preference('party_contacts',choices,path)
    return choices


def periods_for(part):
    """Older sessions keep their original fixed-roster interpretation."""
    raw=part.get('party_periods')
    if not raw:return [dict(at='',seconds=0,members=roster(','.join(part.get('party_members',[]))))]
    return raw

class PartyRewards:
    """Accumulate observed Adena using capture-time roster boundaries."""
    def __init__(self,periods):
        self.boundaries=[p['at'] for p in periods]
        self.own=Counter()
        self.observed=Counter()
        self.names={}
        self.item_units=Counter()
        self.recipient_names={}

    def add(self,events):
        for ts,typ,who,item,q,sp,raw in events:
            if typ not in ('adena','item') or q is None:continue
            key=who.casefold()
            if q>0 and key!='you' and re.fullmatch(r'[\w-]{1,40}',who):
                self.recipient_names.setdefault(key,who)
                if typ=='item':self.item_units[key]+=q
            if typ!='adena':continue
            if key=='you':
                self.own[max(0,bisect_right(self.boundaries,ts)-1)]+=q
            else:
                self.names.setdefault(key,who)
                self.observed[key]+=q


class RosterMemo:
    """Bounded, exact-spelling normalization cache for one live session.

    Values are immutable name/key pairs. Failed validation is never cached.
    Archive reports still use only their own local normalization table.
    """
    LIMIT=64

    def __init__(self):
        self.cache=OrderedDict()

    def get(self,text):
        if text in self.cache:
            self.cache.move_to_end(text)
            return self.cache[text]
        pairs=tuple((name,name.casefold()) for name in roster(text))
        self.cache[text]=pairs
        if len(self.cache)>self.LIMIT:self.cache.popitem(last=False)
        return pairs


def summarize_rewards(parts,*,roster_memo=None):
    """Compute coverage and estimates from accumulated rewards, not raw events.

    Each part is (periods, elapsed seconds, PartyRewards). Configured spelling
    takes precedence across all originals, as in the full archive report.
    """
    observed=Counter(); estimates=Counter(); coverage=Counter(); names={}
    total_estimate=0; configured_seconds=0; configured_count=0
    recipients={};item_units=Counter();configured_names=set()
    # Both passes need the exact normalized roster. Reuse it only within
    # this report, retaining spelling and order for each distinct input.
    normalized={}
    def members_for(period):
        key=','.join(period['members'])
        if key not in normalized:
            normalized[key]=roster_memo.get(key) if roster_memo is not None else tuple((name,name.casefold()) for name in roster(key))
        return normalized[key]
    for periods,seconds,rewards in parts:
        for period in periods:
            for name,key in members_for(period):
                names.setdefault(key,name);configured_names.add(key)
    for periods,seconds,rewards in parts:
        seconds=max(0,seconds);configured=False
        for key,name in rewards.names.items():names.setdefault(key,name)
        observed.update(rewards.observed)
        for key,name in rewards.recipient_names.items():recipients.setdefault(key,names[key] if key in configured_names else name)
        item_units.update(rewards.item_units)
        for i,period in enumerate(periods):
            members=members_for(period)
            if not members:continue
            start=max(0,min(seconds,period['seconds']))
            end=max(start,min(seconds,periods[i+1]['seconds'])) if i+1<len(periods) else seconds
            elapsed=end-start
            configured=True;configured_seconds+=elapsed
            total_estimate+=rewards.own[i]*(1+len(members))
            for name,key in members:
                names.setdefault(key,name)
                estimates[key]+=rewards.own[i];coverage[key]+=elapsed
        configured_count+=int(configured)
    rows=[dict(name=name,observed=observed[key],
               estimate=estimates[key] if key in estimates else None,
               seconds=coverage[key]) for key,name in sorted(names.items())]
    result=dict(rows=rows,estimated_party=total_estimate if configured_count else None,
                seconds=configured_seconds,configured_count=configured_count)
    # Observed recipients are not a roster or proof of party membership
    # duration. Keep the existing Adena estimate model entirely separate.
    if recipients:
        result['observed_recipients']=[dict(name=name,items=item_units[key],
                                            adena=observed[key],configured=key in configured_names)
                                      for key,name in sorted(recipients.items())]
    return result


def report(parts):
    """Account for roster membership at capture time, including late reviews."""
    prepared=[]
    for part in parts:
        periods=periods_for(part)
        rewards=PartyRewards(periods)
        rewards.add(part['events'])
        prepared.append((periods,part['seconds'],rewards))
    return summarize_rewards(prepared)

def live_report(members,seconds,totals):
    # The UI already has aggregated counters: avoid scanning all events on every tick.
    events=[('', 'adena' if item=='Adena' else 'item', who, item, q, 0, '')
            for (who,item),q in totals.items() if item not in ('XP / SP','SP')]
    return report([dict(party_members=members,seconds=seconds,events=events)])

def display_rows(data):
    for row in data['rows']:
        if row['estimate'] is None: continue
        yield (row['name'],'Adena (equal-share estimate)',f"{row['estimate']:,}")
        if row['seconds']>0:
            yield (row['name'],'Adena/hr (estimated)',f"{row['estimate']*3600/row['seconds']:,.0f}")

def summary_text(data):
    lines=[]
    if data['estimated_party'] is not None:
        seconds=data['seconds']; total=data['estimated_party']
        rate=f'{total*3600/seconds:,.0f}/h' if seconds else '—/h'
        lines.append(f'Estimated whole-party Adena: {total:,} ({rate}); configured party periods only. Assumes equal shares; do not add to observed loot.')
    temporary=sum(not r['configured'] for r in data.get('observed_recipients',[]))
    if temporary:
        lines.append(f"Temporary loot recipients: {temporary:,} (observed only; no inferred shares)")
    return '\n'.join(lines)
