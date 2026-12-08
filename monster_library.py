"""Persistent monster profiles and separate, auditable kill identification."""
from bisect import bisect_right
from collections import Counter
from decimal import Decimal
import re
from preferences import read_preferences,write_preference
from drop_targets import clean as clean_drop,display as display_drop,combined_wait,display_kills,kill_label,any_selected_probability,chance,time_label,wait_for_probability,effective_rate

from monster_header import split_name,labelled_rewards as header

def whole(value,low,high):
    try:n=int(str(value).strip())
    except (ValueError,TypeError):raise ValueError('Enter whole numbers for level, base XP and base SP.')
    if not low<=n<=high:raise ValueError(f'Value must be between {low} and {high}.')
    return n

def profile(drop,level,xp,sp,legacy=False):
    d=clean_drop(drop)
    name=d['monster'].strip()
    if not name:raise ValueError('Enter the monster name.')
    name,suffix=split_name(name)
    if suffix and not str(level).strip():level=suffix
    if not name:raise ValueError('Enter the monster name.')
    level=whole(level,1,100) if str(level).strip() else None
    if level is None and not legacy:raise ValueError('Enter monster level.')
    xp=whole(xp,1,10**9) if str(xp).strip() else None
    sp=whole(sp,0,10**9) if str(sp).strip() else None
    if (xp is None or sp is None) and not legacy:raise ValueError('Verify the base XP and SP values from the monster window.')
    label=name+(f' Lv.{level}' if level is not None else '')
    d['monster']=label
    return dict(id=name.casefold()+'|'+str(level or 0),name=name,level=level,xp=xp,sp=sp,drop=d)

def party_key(members):
    if not isinstance(members,(list,tuple)):return ()
    return tuple(sorted({x.strip().casefold() for x in members if isinstance(x,str) and x.strip() and x.strip().casefold()!='you'}))

def empty():return dict(profiles={},active=[],full_solo=False,learned=[],default=None,party_matching=False,party_learned=[])

def _saved_list(raw,key):
    value=raw.get(key,[])
    return value if isinstance(value,list) else []


def load(path=None):
    prefs=read_preferences(path);raw=prefs.get('monster_library')
    if isinstance(raw,dict):
        result=empty()
        profiles=raw.get('profiles',{})
        for p in (profiles.values() if isinstance(profiles,dict) else ()):
            try:
                q=profile(p['drop'],p['level'] or '',p['xp'] if p['xp'] is not None else '',p['sp'] if p['sp'] is not None else '',True)
                result['profiles'][q['id']]=q
            except (ValueError,KeyError,TypeError):continue
        result['active']=list(dict.fromkeys(k for k in _saved_list(raw,'active') if isinstance(k,str) and k in result['profiles']))
        default=raw.get('default')
        # Migrate a previously selected single farming monster when exact matching was off.
        if 'default' not in raw and len(result['active'])==1 and not raw.get('full_solo'):default=result['active'][0]
        result['default']=default if isinstance(default,str) and default in result['active'] else None
        result['full_solo']=raw.get('full_solo') is True
        result['learned']=[x for x in _saved_list(raw,'learned') if isinstance(x,dict) and isinstance(x.get('id'),str) and x['id'] in result['profiles'] and type(x.get('level')) is int and type(x.get('xp')) is int and type(x.get('sp')) is int]
        result['party_matching']=raw.get('party_matching') is True
        seen_party=set()
        for x in _saved_list(raw,'party_learned'):
            if not isinstance(x,dict) or not isinstance(x.get('id'),str) or x['id'] not in result['profiles']:continue
            level,xp,sp=x.get('level'),x.get('xp'),x.get('sp')
            roster=party_key(x.get('party'))
            if roster and type(level) is int and 1<=level<=75 and type(xp) is int and xp>0 and type(sp) is int and sp>=0:
                key=(x['id'],level,xp,sp,roster)
                if key not in seen_party:
                    seen_party.add(key)
                    result['party_learned'].append(dict(id=x['id'],level=level,xp=xp,sp=sp,party=list(roster)))
        return result
    result=empty();old=clean_drop(prefs.get('drop_targets'))
    if old['monster']:
        # A legacy name can survive the drop-table parser but fail profile
        # validation (e.g. whitespace or a title with no monster name).
        # Leave the original preferences untouched for manual recovery.
        try:p=profile(old,'','','',True)
        except (ValueError,TypeError,KeyError):return result
        result['profiles'][p['id']]=p;result['active']=[p['id']];result['default']=p['id']
    return result

def save(lib,path=None):write_preference('monster_library',lib,path)

def expected(p,level):
    if type(level) is not int or p['level'] is None or p['xp'] is None or p['sp'] is None:return None
    factor=Decimal('1.1')**max(0,level-p['level'])
    return int(Decimal(p['xp'])/factor),int(Decimal(p['sp'])/factor)

def context(lib,level,solo,party_members=(),reduced_rewards=False):
    # Formula is a candidate model, not a proven rule for every server state.
    reduced=reduced_rewards is True
    enabled=bool(lib['full_solo'] and solo and type(level) is int and not reduced)
    party=party_key(party_members) if not solo else ()
    party_enabled=bool(lib.get('party_matching') and party and type(level) is int and not reduced)
    # Index only eligible learned rewards once, instead of traversing
    # the entire learned library separately for every active monster.
    # Keep each profile's original order and duplicate observations.
    learned={}
    if (enabled or party_enabled) and lib['active']:
        active=set(lib['active'])
        source=lib['learned'] if enabled else lib.get('party_learned',[])
        for x in source:
            if x['id'] in active and x['level']==level and (enabled or party_key(x['party'])==party):
                learned.setdefault(x['id'],[]).append([x['xp'],x['sp']])
    candidates=[]
    for k in lib['active']:
        p=lib['profiles'][k];pair=expected(p,level) if enabled else None
        pairs=[list(pair)] if pair is not None else []
        pairs.extend(learned.get(k,()))
        candidates.append(dict(id=k,name=p['drop']['monster'],pairs=pairs))
    default=next((dict(id=p['id'],name=p['name']) for p in candidates if p['id']==lib.get('default')),None)
    result=dict(level=level,normal=enabled,solo=bool(solo),party=list(party),party_matching=party_enabled,candidates=candidates,default=default)
    if reduced:result['reduced_rewards']=True
    return result

class LiveContextCache:
    """One private reward-model snapshot; never cache capture timestamps.

    Build an exact input key from the active profiles and relevant learned
    claims, not the library object's identity. In-place edits, changed
    party membership, level, reduced rewards and Decimal policy must all
    remain visible before the next event is classified. Return a detached
    context only when the caller's timeline actually needs a new entry.
    """
    def __init__(self):
        self.key=None;self.value=None

    def changed(self,lib,level,solo,party_members,reduced_rewards,previous):
        from decimal import getcontext
        from copy import deepcopy
        reduced=reduced_rewards is True
        party=party_key(party_members) if not solo else ()
        enabled=bool(lib['full_solo'] and solo and type(level) is int and not reduced)
        party_enabled=bool(lib.get('party_matching') and party and type(level) is int and not reduced)
        active=tuple(lib['active'])
        profiles=tuple((k,lib['profiles'][k]['drop']['monster'],
                        *(lib['profiles'][k][field] for field in ('level','xp','sp') if enabled))
                       for k in active)
        learned=()
        if (enabled or party_enabled) and active:
            wanted=set(active)
            source=lib['learned'] if enabled else lib.get('party_learned',[])
            learned=tuple((x['id'],x['xp'],x['sp']) for x in source
                          if x['id'] in wanted and x['level']==level and (enabled or party_key(x['party'])==party))
        ctx=getcontext()
        key=(type(level),level,bool(solo),party,reduced,enabled,party_enabled,profiles,
             lib.get('default'),learned,ctx.prec,ctx.rounding,ctx.Emin,ctx.Emax,ctx.clamp,tuple(ctx.traps.items()))
        if self.key!=key:
            value=context(lib,level,solo,party_members,reduced_rewards=reduced_rewards)
            self.value=value;self.key=key
        return deepcopy(self.value) if previous!=self.value else None


def _context_timestamp(entry):return entry['at']

def at_context(timeline,ts):
    i=bisect_right(timeline,ts,key=_context_timestamp)-1
    return timeline[i]['context'] if i>=0 else dict(level=None,normal=False,candidates=[])

def reward(e):
    return e[1]=='xp' and e[2].casefold()=='you' and (e[4] is not None or e[5] is not None)

def suggestions(e,ctx):
    """Exact matches first; reduced shares are hints only, not assignments.

    The observed XP and SP must be compatible with one common fraction
    (allow one unit of truncation in both rewards). This is a heuristic,
    not a verified implementation of Reborn's damage-sharing mechanics.
    """
    xp,sp=e[4:6]
    if ctx.get('reduced_rewards') is True:return []
    if type(xp) is not int or type(sp) is not int or xp<=0 or sp<0:return []
    exact=[];reduced=[]
    for p in ctx.get('candidates',[]):
        if [xp,sp] in p['pairs']:
            exact.append(p['name']);continue
        for base_xp,base_sp in p['pairs']:
            if not 0<xp<base_xp or not 0<=sp<=base_sp:continue
            lo=max(Decimal(xp)/base_xp,Decimal(sp)/base_sp if base_sp else Decimal(0))
            hi=min(Decimal(xp+1)/base_xp,Decimal(sp+1)/base_sp if base_sp else Decimal(1))
            if lo<hi:
                reduced.append(p['name']+f' (~{100*xp/base_xp:.0f}% XP)');break
    return exact+reduced

def classify(e,ctx):
    xp,sp=e[4:6]
    result=dict(id=None,name=None,method='unknown',xp=xp,sp=sp,context=ctx)
    if ctx.get('reduced_rewards') is not True and type(xp) is int and type(sp) is int and (ctx.get('normal') or ctx.get('party_matching')):
        matches=[p for p in ctx['candidates'] if [xp,sp] in p['pairs']]
        # A verified unique signature takes priority over an assumed default.
        if len(matches)==1 and all(p['pairs'] for p in ctx['candidates']):
            result.update(id=matches[0]['id'],name=matches[0]['name'],method='party_signature' if ctx.get('party_matching') else 'signature')
            return result
        if len(matches)>1:result['method']='ambiguous'
    default=ctx.get('default')
    if default and reward(e) and (type(xp) is int and xp>0 or type(sp) is int and sp>0):
        result.update(id=default['id'],name=default['name'],method='default')
    return result

def sync(events,records,timeline,start=0):
    # Indexes are stable: OCR reviews append or replace in place, never reorder.
    for i in range(start,len(events)):
        e=events[i]
        if not reward(e):continue
        key=str(i);old=records.get(key)
        if old and old['method'] in ('manual','manual_unknown'):continue
        if old and (old['xp'],old['sp'])==tuple(e[4:6]):continue
        if old:ctx=old['context']
        else:ctx=at_context(timeline,e[0])
        records[key]=classify(e,ctx)

def assign(records,events,indices,p):
    for i in indices:
        if i<0 or i>=len(events) or not reward(events[i]):raise ValueError('Kill no longer exists.')
    for i in indices:
        e=events[i];key=str(i);old=records.get(key,{})
        records[key]=dict(id=p['id'] if p else None,name=p['drop']['monster'] if p else None,method='manual' if p else 'manual_unknown',xp=e[4],sp=e[5],context=old.get('context',dict(level=None,normal=False,candidates=[])))

def learning_signature(records,indices,party=False):
    """Capture-time eligibility, independent of automatic matching opt-in."""
    if not indices:raise ValueError('Select at least one kill to learn.')
    entries=[records.get(str(i),{}) for i in indices]
    keys=set()
    for entry in entries:
        ctx=entry.get('context',{})
        if ctx.get('reduced_rewards') is True:
            raise ValueError('Cannot learn normal reward signatures from a marked reduced-reward period. Assign the monster without learning.')
        # Old archives only prove solo when normal matching was enabled.
        roster=party_key(ctx.get('party'))
        if party:
            if not roster or ctx.get('solo') is True:
                raise ValueError('Learning a party signature requires the recorded party roster at capture time.')
        elif ctx.get('solo',ctx.get('normal')) is not True:
            raise ValueError('Choose party signature learning for party kills; solo context is required for normal solo signatures.')
        level=ctx.get('level')
        if type(level) is not int or not 1<=level<=75:
            raise ValueError('Learning requires a known player level at capture time. Bind player status or set the level manually before farming.')
        xp,sp=entry.get('xp'),entry.get('sp')
        if type(xp) is not int or type(sp) is not int or xp<=0 or sp<0:
            raise ValueError('Learning requires complete positive XP and non-negative SP. Resolve partial OCR reviews first.')
        keys.add((level,xp,sp,roster) if party else (level,xp,sp))
    if len(keys)!=1:raise ValueError('Select kills with the same player level, XP/SP reward and party roster.')
    return next(iter(keys))


def learn(lib,records,indices,p,party=False):
    signature=learning_signature(records,indices,party)
    level,xp,sp=signature[:3]
    item=dict(id=p['id'],level=level,xp=xp,sp=sp)
    if party:item['party']=list(signature[3])
    bucket=lib.setdefault('party_learned',[]) if party else lib['learned']
    if item not in bucket:bucket.append(item)
    return item

def activate_learned_signature(lib,item):
    """Apply the matching/roster choices explicitly confirmed in the review dialog.

    Learning alone remains independent of activation for other callers.
    Existing defaults and the other reward mode are left unchanged.
    """
    key=item['id']
    if key not in lib['profiles']:raise ValueError('Monster profile no longer exists.')
    party=bool(item.get('party'))
    bucket=lib.get('party_learned',[]) if party else lib['learned']
    if item not in bucket:raise ValueError('Learn the signature before activating it.')
    if key not in lib['active']:lib['active'].append(key)
    lib['party_matching' if party else 'full_solo']=True

def accumulate_counts(events,records,result,names,start=0):
    unknown=0
    for i in range(start,len(events)):
        e=events[i]
        if not reward(e):continue
        r=records.get(str(i),{})
        if r.get('id'):
            result[r['id']]+=1;names[r['id']]=r['name']
        else:unknown+=1
    return unknown

def counts(events,records):
    result=Counter();names={}
    unknown=accumulate_counts(events,records,result,names)
    return result,names,unknown


class LiveMonsterCounts:
    """Append-only live cache. Explicitly invalidate after in-place corrections."""
    def __init__(self):
        self.invalidate()

    def invalidate(self):
        self.events=None;self.records=None;self.tracking=None
        self.offset=0;self.result=Counter();self.names={};self.unknown=0

    def update(self,events,records,timeline,tracking):
        if (self.events is not events or self.records is not records
                or self.tracking!=tracking or len(events)<self.offset):
            self.invalidate()
            self.events=events;self.records=records;self.tracking=tracking
        try:
            if self.offset<len(events):
                if tracking:sync(events,records,timeline,self.offset)
                self.unknown+=accumulate_counts(events,records,self.result,self.names,self.offset)
                self.offset=len(events)
        except Exception:
            self.invalidate()
            raise
        return self.result.copy(),dict(self.names),self.unknown

def history_counts(parts):
    total=Counter();unknown=0
    for p in parts:
        c,n,u=counts(p['events'],p.get('monster_kills',{}))
        for k,v in c.items():total[n[k]]+=v
        unknown+=u
    return dict(counts=dict(total),unknown=unknown)

def forecasts(lib,c,seconds):
    rows=[]
    for k in lib['active']:
        p=lib['profiles'][k];rate,drops=display_drop(p['drop'],c[k],seconds)
        for name,value in drops:rows.append((p['drop']['monster']+' · '+name,value))
        if len(drops)>1:rows.append((p['drop']['monster']+' · Any selected',combined_wait(p['drop'],rate)))
    return rows

def hud_forecasts(lib):
    """Compact name-only monster labels; preserve profile identity and levels."""
    rows=[]
    for k in lib['active']:
        p=lib['profiles'][k]
        label=p['name']
        drops=display_kills(p['drop'])
        for name,value in drops:rows.append((label+' · '+name,value))
        if len(drops)>1:rows.append((label+' · Any selected',kill_label(any_selected_probability(p['drop']))))
    return rows


class OverviewForecastCache:
    """Compile selected probabilities once; derive waits from the current rate.

    One immutable key detects even in-place profile edits. Only display
    results are cached, never kill accounting or session timing.
    """
    def __init__(self):
        self.key=None
        self.prepared=()
        self.rate_key=None
        self.forecast_rows=()

    def get(self,lib,counts,seconds):
        from decimal import getcontext
        ctx=getcontext()
        profiles=[]
        for k in lib['active']:
            drop=lib['profiles'][k]['drop']
            rows=drop['rows']
            selected=tuple((i,rows[i]['name'],rows[i]['group'],rows[i]['chance'],rows[i].get('group_id'))
                           for i in drop['selected'])
            profiles.append((k,drop['monster'],selected))
        key=(tuple(profiles),ctx.prec,ctx.rounding,ctx.Emin,ctx.Emax,ctx.clamp,tuple(ctx.traps.items()))
        if key!=self.key:
            prepared=[]
            for k,label,_ in profiles:
                drop=lib['profiles'][k]['drop']
                items=[(label+' · '+drop['rows'][i]['name'],chance(drop['rows'][i]))
                       for i in drop['selected']]
                if len(items)>1:items.append((label+' · Any selected',any_selected_probability(drop)))
                prepared.append((k,tuple(items)))
            self.prepared=tuple(prepared);self.key=key
            self.rate_key=None
        rates=[]
        for k,items in self.prepared:
            # Read live rates every time, including edits to fixed overrides.
            override=lib['profiles'][k]['drop']['rate']
            kills=counts[k]
            rates.append(effective_rate(override,kills,seconds))
        # Preserve exact numeric type and decimal spelling consumed by
        # wait_for_probability. Only cache immutable presentation results.
        rate_key=tuple((type(rate),str(rate)) for rate in rates)
        if self.rate_key==rate_key:return list(self.forecast_rows)
        result=[]
        for (_,items),rate in zip(self.prepared,rates):
            result.extend((name,'Verify groups' if p is None else time_label(wait_for_probability(p,rate)))
                          for name,p in items)
        self.forecast_rows=tuple(result);self.rate_key=rate_key
        return result


class HudForecastCache:
    """One static kills-to-drop report, independent of session time.

    Only selected rows are relevant. Include original indices for correct
    deduplication of grouped choices. A fresh immutable key detects edits
    even when a caller mutates a profile in place.
    """
    def __init__(self):
        self.key=None
        self.rows=()

    def get(self,lib,limit=12):
        from decimal import getcontext
        ctx=getcontext()
        profiles=[]
        for k in lib['active']:
            p=lib['profiles'][k];drop=p['drop']
            rows=drop['rows']
            selected=tuple((i,rows[i]['name'],rows[i]['group'],rows[i]['chance'],rows[i].get('group_id'))
                           for i in drop['selected'])
            profiles.append((k,p['name'],selected))
        key=(tuple(profiles),ctx.prec,ctx.rounding,ctx.Emin,ctx.Emax,ctx.clamp,tuple(ctx.traps.items()))
        if key!=self.key:
            rows=tuple(hud_forecasts(lib))
            self.rows=rows;self.key=key
        # Do not let a presentation consumer mutate cached results.
        return list(self.rows[:limit])
