"""Local session archive. Merges reference unique original sessions, never duplicate loot."""
import json, sqlite3, uuid
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from itertools import chain
from pathlib import Path
from review import Review, ReviewQueue
from settings import settings_path
from party import report as party_report
from consumable_costs import cost_report, clean_prices
from loot_values import loot_report
from monster_library import history_counts
from performance_stats import performance
from character_identity import clean_character
from target_tracking import TargetTimeline,validate_tracking

AUTO_CHARACTER_DESTINATION='@character'


def now(): return datetime.now().isoformat(timespec='seconds')
def new_id(): return uuid.uuid4().hex
def duration(seconds):
    s=int(seconds); return f'{s//3600:02}:{s%3600//60:02}:{s%60:02}'
def rate(total, seconds):
    if seconds<=0:return '—'
    if isinstance(total,Decimal) or isinstance(seconds,Decimal):
        total=Decimal(str(total));seconds=Decimal(str(seconds))
    return f'{total*3600/seconds:,.0f}'
def totals_for(events):
    totals=Counter()
    for ts,typ,who,item,q,sp,raw in events:
        if q is not None and typ!='consumable': totals[who,item]+=q
        if typ=='xp' and sp is not None: totals[who,'SP']+=sp
    return totals


def consumables_for(events):
    totals=Counter()
    for _,typ,_,item,q,_,_ in events:
        if typ=='consumable' and q is not None:totals[item]+=q
    return totals


def count_kills(events):
    """One recorded personal XP event equals one estimated kill, even if partial."""
    return sum(1 for _,typ,who,_,xp,sp,_ in events
               if typ=='xp' and who.casefold()=='you' and (xp is not None or sp is not None))


def snapshot(app):
    result=dict(start=app.session_date, end=app.session_end or now(), seconds=app.active_seconds,
                character=clean_character(getattr(app,'session_character',None)),
                character_changed=getattr(app,'session_character_changed',False) is True,
                events=app.events, raw=app.raw, gaps=app.gaps, party_members=list(getattr(app,'party_members',[])),
                party_periods=[dict(at=p['at'],seconds=p['seconds'],members=list(p['members'])) for p in getattr(app,'party_periods',[])],
                sp_anchor=getattr(app,'sp_anchor',None),
                monster_kills=getattr(app,'monster_kills',{}),monster_contexts=getattr(app,'monster_contexts',[]),monster_tracking=getattr(app,'monster_tracking',False),
                consumable_prices=clean_prices(getattr(app,'session_prices',{})),
                loot_prices=clean_prices(getattr(app,'session_loot_prices',{})),
                reviews=[asdict(r) for r in app.reviews.pending.values()],
                next_review=app.reviews.next_id, complete=app.session_complete if app.session_complete is not None else not(app.running or app.pending))
    recorder=vars(app).get('target_timeline')
    stored=vars(app).get('target_tracking')
    tracking=recorder.archive_data() if isinstance(recorder,TargetTimeline) else validate_tracking(stored)
    if tracking is not None:result['target_tracking']=tracking
    return result


def review_queue(data):
    q=ReviewQueue(); q.pending={r['id']:Review(**r) for r in data['reviews']}; q.next_id=data['next_review']; return q


class Archive:
    def __init__(self,path=None):
        self.path=Path(path) if path is not None else settings_path().with_name('sessions.sqlite3')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL)')
            db.execute("CREATE TABLE IF NOT EXISTS folders (id TEXT PRIMARY KEY, name TEXT NOT NULL, parent TEXT NOT NULL DEFAULT '')")
            db.execute("CREATE TABLE IF NOT EXISTS folder_placements (id TEXT PRIMARY KEY, folder TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS history_preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path)
        try:
            with db: yield db
        finally: db.close()
    @staticmethod
    def _name(name):
        name=name.strip()
        if not name or len(name)>150: raise ValueError('Enter a name between 1 and 150 characters.')
        return name
    def save(self,id,name,data):
        # Prepare the compact payload before acquiring the write lock.
        # Keep the existing JSON schema readable by earlier tracker versions.
        name=self._name(name)
        with performance.timed('checkpoint_encode'):
            payload=json.dumps(data,separators=(',',':'))
        # Updates never overwrite a name assigned in the history window.
        with performance.timed('checkpoint_commit'):
            with self.db() as db:
                db.execute('BEGIN IMMEDIATE')
                existing=db.execute('SELECT kind FROM sessions WHERE id=?',(id,)).fetchone()
                if existing is not None and existing[0]!='original':
                    raise ValueError('Cannot checkpoint over a merged or non-original session.')
                if existing is None and db.execute('SELECT 1 FROM folders WHERE id=?',(id,)).fetchone():
                    raise ValueError('Session ID conflicts with an archive folder.')
                # Only inspect previous identity for an unplaced named
                # session. Avoid fetching/decoding the full history at each
                # ordinary checkpoint. JSON extraction remains inside SQLite.
                character=clean_character(data.get('character'))
                automatic=self._automatic_character_folders(db) if character or existing is None else False
                route=bool(automatic and character and not data.get('character_changed')
                           and not db.execute('SELECT 1 FROM folder_placements WHERE id=?',(id,)).fetchone())
                if route and existing is not None:
                    previous=db.execute("SELECT json_extract(data,'$.character') FROM sessions WHERE id=?",(id,)).fetchone()
                    route=not clean_character(previous[0])
                # Keep the conflict-target UPSERT: SQLite also rejects a
                # damaged schema without the required unique key. No-op
                # writes preserve user-assigned names and avoid dirty pages.
                db.execute("INSERT INTO sessions VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data WHERE sessions.kind='original' AND sessions.data<>excluded.data",(id,name,'original',payload))
                if existing is None:
                    folder=self._default_folder(db)
                    if folder or not automatic:db.execute('INSERT INTO folder_placements VALUES (?,?)',(id,folder))
                # Initial checkpoints precede name OCR. Attach a newly
                # confirmed name only once, never override an explicit
                # placement (including a manual move to History root).
                if route and not db.execute('SELECT 1 FROM folder_placements WHERE id=?',(id,)).fetchone():
                    folder=self._character_folder(db,character)
                    if folder:db.execute('INSERT INTO folder_placements VALUES (?,?)',(id,folder))
    def inspect(self):
        from archive_health import inspect_archive
        return inspect_archive(self.path)
    def backup(self,destination):
        from archive_health import backup_archive
        return backup_archive(self.path,destination)
    def records(self):
        # Decode one row at a time; do not retain all serialized payloads
        # alongside their decoded event lists.
        with self.db() as db:return self._session_records(db)

    @staticmethod
    def _record(db,id):
        row=db.execute('SELECT id,name,kind,data FROM sessions WHERE id=?',(id,)).fetchone()
        if row is None:raise KeyError(id)
        i,n,k,d=row
        return dict(id=i,name=n,kind=k,data=json.loads(d))

    def record(self,id):
        """Load only the selected session, never unrelated event histories."""
        with self.db() as db:return self._record(db,id)

    def target_history(self,ids=None):
        """On-demand read-only target index; merged sources count only once."""
        from target_history import aggregate_targets
        with self.db() as db:
            db.execute('BEGIN')
            labels={}
            def original(i,name,data):
                labels[i]=dict(name=name,start=data.get('start',''))
                return i,data
            if ids is None:
                rows=db.execute("SELECT id,name,data FROM sessions WHERE kind='original' ORDER BY id")
                report=aggregate_targets(original(i,n,json.loads(raw)) for i,n,raw in rows)
            else:
                records=self._session_records(db,structure_only=True)
                sources=self.sources(ids,records)
                report=aggregate_targets(original(i,records[i]['name'],self._record(db,i)['data']) for i in sources)
            report['session_labels']=labels
            return report

    def _report_records(self,id):
        """Read one report and its unique originals in a consistent transaction."""
        with self.db() as db:
            db.execute('BEGIN')
            selected=self._record(db,id)
            records={id:selected}
            if selected['kind']=='merged':
                for source in dict.fromkeys(selected['data']['sources']):
                    if source in records:continue
                    try:records[source]=self._record(db,source)
                    except KeyError:raise ValueError('Report references a missing or invalid original session. Check archive integrity.') from None
            return records

    @staticmethod
    def _session_records(db,structure_only=False):
        # Structural operations need group links and original identities,
        # not the full original session payloads. Keep other kinds intact.
        data="CASE WHEN kind='original' THEN '{}' ELSE data END" if structure_only else "data"
        return {i:dict(id=i,name=n,kind=k,data=json.loads(d)) for i,n,k,d in db.execute('SELECT id,name,kind,'+data+' FROM sessions')}

    @staticmethod
    def _organised(db,structure_only=False):
        records=Archive._session_records(db,structure_only)
        for i,n,p in db.execute('SELECT id,name,parent FROM folders'):
            records[i]=dict(id=i,name=n,kind='folder',data={},folder=p)
        for i,p in db.execute('SELECT id,folder FROM folder_placements'):
            if i in records and records[i]['kind']!='folder':records[i]['folder']=p
        return records
    def organised_records(self):
        # Sessions, folders and placements form one logical snapshot.
        with self.db() as db:
            db.execute('BEGIN')
            return self._organised(db)
    @staticmethod
    def _default_folder(db):
        row=db.execute("SELECT value FROM history_preferences WHERE key='destination'").fetchone()
        return row[0] if row and db.execute('SELECT 1 FROM folders WHERE id=?',(row[0],)).fetchone() else ''
    @staticmethod
    def _character_folder(db,character):
        # Reuse a uniquely named top-level section, case-insensitively.
        # An ambiguous existing name is safer left at root.
        matches=[i for i,n in db.execute("SELECT id,name FROM folders WHERE parent=''")
                 if n.casefold()==character.casefold()]
        if len(matches)>1:return ''
        if matches:return matches[0]
        i=new_id()
        db.execute("INSERT INTO folders VALUES (?,?,?)",(i,character,''))
        return i
    @staticmethod
    def _automatic_character_folders(db):
        row=db.execute("SELECT value FROM history_preferences WHERE key='destination'").fetchone()
        return row is None
    def automatic_character_folders(self):
        with self.db() as db:return self._automatic_character_folders(db)
    def default_folder(self):
        with self.db() as db:return self._default_folder(db)
    def set_default_folder(self,folder):
        with self.db() as db:
            if folder==AUTO_CHARACTER_DESTINATION:
                db.execute("DELETE FROM history_preferences WHERE key='destination'")
                return
            if folder and not db.execute('SELECT 1 FROM folders WHERE id=?',(folder,)).fetchone():raise ValueError('Folder no longer exists.')
            db.execute("INSERT INTO history_preferences VALUES ('destination',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(folder,))
    def create_folder(self,name,parent=''):
        i=new_id()
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if parent and not db.execute('SELECT 1 FROM folders WHERE id=?',(parent,)).fetchone():raise ValueError('Parent folder no longer exists.')
            db.execute('INSERT INTO folders VALUES (?,?,?)',(i,self._name(name),parent))
        return i
    def move_entries(self,ids,folder=''):
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            records=self._organised(db,structure_only=True)
            for i in folder_move_plan(records,ids,folder):
                if records[i]['kind']=='folder':db.execute('UPDATE folders SET parent=? WHERE id=?',(folder,i))
                else:db.execute('INSERT INTO folder_placements VALUES (?,?) ON CONFLICT(id) DO UPDATE SET folder=excluded.folder',(i,folder))
    def delete_entries(self,ids,protected=()):
        """Remove selected records atomically. Folder deletion promotes contents."""
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            records=self._organised(db,structure_only=True)
            removed,updates,moves=deletion_plan(records,ids,protected)
            destination=self._default_folder(db)
            if destination in removed:
                parent=records[destination].get('folder','')
                seen=set()
                while parent in removed and parent not in seen:
                    seen.add(parent);parent=records[parent].get('folder','')
                if parent in seen:parent=''
                db.execute("UPDATE history_preferences SET value=? WHERE key='destination'",(parent,))
            for i,folder in moves.items():
                if records[i]['kind']=='folder':db.execute('UPDATE folders SET parent=? WHERE id=?',(folder,i))
                else:db.execute('INSERT INTO folder_placements VALUES (?,?) ON CONFLICT(id) DO UPDATE SET folder=excluded.folder',(i,folder))
            for i,data in updates.items():db.execute('UPDATE sessions SET data=? WHERE id=?',(json.dumps(data),i))
            for i in removed:
                db.execute('DELETE FROM folders WHERE id=?',(i,))
                db.execute('DELETE FROM sessions WHERE id=?',(i,))
                db.execute('DELETE FROM folder_placements WHERE id=?',(i,))
        return removed
    def rename(self,id,name):
        name=self._name(name)
        with self.db() as db:
            if not db.execute('UPDATE sessions SET name=? WHERE id=?',(name,id)).rowcount and not db.execute('UPDATE folders SET name=? WHERE id=?',(name,id)).rowcount:raise ValueError('Entry not found.')
    @staticmethod
    def sources(ids,records):
        out=[];seen=set()
        for id in ids:
            if id not in records:raise ValueError('Entry no longer exists.')
            r=records[id]
            if r['kind']=='folder':raise ValueError('Folders organise sessions; select sessions or merged reports to merge.')
            if r['kind'] not in ('original','merged'):raise ValueError('Unknown session type.')
            for source in ([id] if r['kind']=='original' else r['data']['sources']):
                if source not in records or records[source]['kind']!='original':raise ValueError('Report references a missing or invalid original session. Check archive integrity.')
                if source not in seen:seen.add(source);out.append(source)
        return out
    def merge(self,ids,name):
        ids=list(dict.fromkeys(ids));id=new_id();name=self._name(name)
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            records=self._organised(db,structure_only=True);sources=self.sources(ids,records)
            if len(sources)<2:raise ValueError('Select at least two distinct original sessions.')
            covered={s for i in ids if records[i]['kind']=='merged' for s in self.sources([i],records)}
            children=[i for i in ids if records[i]['kind']=='merged' or i not in covered]
            db.execute('INSERT INTO sessions VALUES (?,?,?,?)',(id,name,'merged',json.dumps(dict(sources=sources,children=children))))
            locations={records[i].get('folder','') for i in ids}
            if len(locations)==1:
                folder=next(iter(locations))
                if folder:db.execute('INSERT INTO folder_placements VALUES (?,?)',(id,folder))
        return id
    def add_to_group(self,target,ids):
        """Add references to a group, atomically updating all ancestor totals."""
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            records=self._session_records(db,structure_only=True)
            plan=group_drop_plan(records,target,ids)
            for i,data in plan.items():
                db.execute("UPDATE sessions SET data=? WHERE id=? AND kind='merged'",(json.dumps(data),i))
        return bool(plan)
    @staticmethod
    def _original_table(p):
        totals=Counter();kills=0
        for _,typ,who,item,q,sp,_ in p['events']:
            if who=='You' and typ!='consumable' and item in ('XP / SP','Adena') and q is not None:
                totals[who,item]+=q
            if typ=='xp' and who.casefold()=='you' and (q is not None or sp is not None):kills+=1
        return dict(seconds=p['seconds'],start=p['start'],totals=totals,kills=kills,pending=len(p['reviews']),complete=p['complete'],character=clean_character(p.get('character')),character_changed=p.get('character_changed') is True)

    def overview(self):
        """Read structure and lightweight totals in one transaction.

        Decode one original at a time; keep no raw chat or event lists in
        the returned model. Selected detail reports use targeted reads.
        """
        with self.db() as db:
            db.execute('BEGIN')
            records=self._organised(db,structure_only=True)
            originals={}
            for i,raw in db.execute("SELECT id,data FROM sessions WHERE kind='original'"):
                originals[i]=self._original_table(json.loads(raw))
            return records,self._table_from_originals(records,originals)

    def table_summaries(self,records=None):
        """Compute each original's table totals once, without detail reports."""
        if records is None:return self.overview()[1]
        originals={i:self._original_table(r['data']) for i,r in records.items() if r['kind']=='original'}
        return self._table_from_originals(records,originals)

    def _table_from_originals(self,records,originals):
        result={}
        for i,r in records.items():
            if r['kind']=='folder':continue
            sources=self.sources([i],records)
            if not sources:raise ValueError('Report has no original sessions. Check archive integrity.')
            # Match full report accumulation order for fractional session durations.
            parts=sorted((originals[s] for s in sources),key=lambda p:p['start'])
            totals=Counter()
            for p in parts:totals.update(p['totals'])
            result[i]=dict(id=i,name=r['name'],kind=r['kind'],sources=sources,
                seconds=sum(p['seconds'] for p in parts),start=min(p['start'] for p in parts),
                totals=totals,kills=sum(p['kills'] for p in parts),pending=sum(p['pending'] for p in parts),
                complete=all(p['complete'] for p in parts),
                characters=sorted({p['character'] for p in parts if p['character']},key=str.casefold),
                character_changed=any(p['character_changed'] for p in parts))
        return result
    def summary(self,id,records=None,*,include_payload=True):
        """Complete report by default; presentation may omit raw event payloads."""
        if records is None: records=self._report_records(id)
        r=records[id]; sources=self.sources([id],records)
        parts=sorted((records[s]['data'] for s in sources),key=lambda p:p['start'])
        if include_payload:
            result=dict(r,events=[tuple(e) for p in parts for e in p['events']],
                        raw=[tuple(e) for p in parts for e in p['raw']])
            totals=totals_for(result['events']);kills=count_kills(result['events'])
        else:
            # The detail view uses aggregates only. Do not allocate flattened
            # event/raw lists or keep the selected original's entire payload.
            result={k:v for k,v in r.items() if k!='data'}
            totals=totals_for(chain.from_iterable(p['events'] for p in parts))
            kills=sum(count_kills(p['events']) for p in parts)
        result['characters']=sorted({name for p in parts if (name:=clean_character(p.get('character')))},key=str.casefold)
        result['character_changed']=any(p.get('character_changed') is True for p in parts)
        result.update(sources=sources,seconds=sum(p['seconds'] for p in parts),start=min(p['start'] for p in parts),end=max(p['end'] for p in parts),totals=totals,kills=kills,monsters=history_counts(parts),consumable_report=cost_report(parts),loot_report=loot_report(parts),party=party_report(parts),pending=sum(len(p['reviews']) for p in parts),gaps=sum(p['gaps'] for p in parts),complete=all(p['complete'] for p in parts))
        return result


def history_children(records):
    """Display-only hierarchy. Legacy reports have original sessions as children.

    Shared originals or reports may appear in more than one parent; the archive
    retains a single record and all calculations still use unique sources.
    """
    children={};source_cache={}
    for i,r in records.items():
        if r['kind']!='merged':continue
        sources=set(r['data']['sources'])
        valid=[];accepted=set();represented=set()
        # Only accept children actually represented in this report's totals.
        # Reuse the validated source set immediately, rather than resolving
        # each accepted child a second time to compute coverage.
        for child in r['data'].get('children',r['data']['sources']):
            if child==i or child not in records or child in accepted or records[child]['kind']=='folder':continue
            # Shared groups/originals can occur under many parents. The
            # structural snapshot is immutable for this traversal.
            if child not in source_cache:source_cache[child]=set(Archive.sources([child],records))
            child_sources=source_cache[child]
            if child_sources and child_sources<=sources:
                valid.append(child);accepted.add(child);represented.update(child_sources)
        valid.extend(s for s in r['data']['sources'] if s not in represented and s in records)
        children[i]=valid
    return children

def history_forest(records,summaries):
    """Return stable paths in display order, with cycles guarded defensively."""
    children=history_children(records)
    attached={i for group in children.values() for i in group}
    for i,r in records.items():
        parent=r.get('folder','')
        if parent in records and records[parent]['kind']=='folder' and parent!=i:
            children.setdefault(parent,[]).append(i);attached.add(i)
    def ordered(ids):
        folders=sorted((i for i in ids if records[i]['kind']=='folder'),key=lambda i:(records[i]['name'].casefold(),i))
        sessions=sorted((i for i in ids if records[i]['kind']!='folder'),key=lambda i:(summaries[i]['start'],i),reverse=True)
        return folders+sessions
    reached=set();ordered_children={}
    def child_order(i):
        if i not in ordered_children:ordered_children[i]=tuple(ordered(children.get(i,[])))
        return ordered_children[i]
    def walk(i,path):
        # Iterative depth-first traversal: shared children still appear
        # beneath each valid parent, while only path-local cycles are skipped.
        active=set(path);trail=list(path)
        if i in active:return
        trail.append(i);active.add(i);reached.add(i)
        yield tuple(trail)
        stack=[iter(child_order(i))]
        while stack:
            child=next(stack[-1],None)
            if child is None:
                stack.pop();active.remove(trail.pop());continue
            if child in active:continue
            trail.append(child);active.add(child);reached.add(child)
            yield tuple(trail)
            stack.append(iter(child_order(child)))
    roots=(set(records)-attached)|{i for i,r in records.items() if r.get('folder',None)==''}
    for i in ordered(roots):
        yield from walk(i,())
    # Corrupt/cyclic legacy metadata must not make records disappear.
    for i in ordered(records):
        if i not in reached:yield from walk(i,())


def group_drop_plan(records,target,ids):
    """Pure planning step; no modifications to the supplied records."""
    if target not in records or records[target]['kind']!='merged':
        raise ValueError('Drop onto an existing group.')
    ids=list(dict.fromkeys(ids))
    if any(i not in records for i in ids):raise ValueError('Session no longer exists.')
    children=history_children(records)
    def descendants(i):
        seen=set();pending=[i]
        while pending:
            j=pending.pop()
            if j in seen:continue
            seen.add(j);pending.extend(children.get(j,[]))
        return seen
    if any(target in descendants(i) for i in ids):
        raise ValueError('Cannot drop a group onto itself or one of its descendants.')
    before=set(Archive.sources([target],records))
    added=[i for i in ids if not set(Archive.sources([i],records))<=before]
    if not added:return {}
    # Avoid redundant direct original links when a dragged group covers them.
    covered={s for i in added if records[i]['kind']=='merged' for s in Archive.sources([i],records)}
    added=[i for i in added if records[i]['kind']=='merged' or i not in covered]
    links=list(dict.fromkeys(children[target]+added))
    updated=dict(records[target]['data'],children=links,sources=Archive.sources([target,*added],records))
    plan={target:updated}
    # Propagate new unique sources to every ancestor, including shared groups.
    # Iterate to a fixed point, keeping each ancestor's old sources intact.
    while True:
        changed=False
        for i,links in children.items():
            if i==target:continue
            if not any(c in plan for c in links):continue
            current=plan.get(i,records[i]['data'])
            sources=list(current['sources']);known=set(sources)
            for c in links:
                for source in (plan[c]['sources'] if c in plan else Archive.sources([c],records)):
                    if source not in known:
                        known.add(source);sources.append(source)
            if sources!=current['sources']:
                plan[i]=dict(current,children=links,sources=sources);changed=True
        if not changed:break
    return plan


def folder_move_plan(records,ids,folder):
    ids=list(dict.fromkeys(ids))
    if folder and (folder not in records or records[folder]['kind']!='folder'):raise ValueError('Choose a folder or the history root.')
    if any(i not in records for i in ids):raise ValueError('Entry no longer exists.')
    ancestors=set();p=folder
    while p:
        if p in ancestors:raise ValueError('Invalid folder hierarchy.')
        ancestors.add(p);p=records.get(p,{}).get('folder','')
    if any(i in ancestors for i in ids):raise ValueError('Cannot move a folder into itself or a descendant.')
    # When both a folder and its child are selected, move the folder only.
    selected=set(ids)
    def nested(i):
        seen=set();p=records[i].get('folder','')
        while p and p not in seen:
            if p in selected:return True
            seen.add(p);p=records.get(p,{}).get('folder','')
        return False
    return [i for i in ids if not nested(i)]

def deletion_plan(records,ids,protected=()):
    removed=set(ids)
    if not removed<=records.keys():raise ValueError('Entry no longer exists.')
    if removed.intersection(protected):raise ValueError('Stop the active session before deleting it.')
    # Remove deleted original references in every report. A group with
    # surviving sources remains useful, even if reduced to a single source.
    originals={i for i in removed if records[i]['kind']=='original'}
    for i,r in records.items():
        if r['kind']=='merged' and not any(s not in originals and s in records for s in r['data']['sources']):removed.add(i)
    updates={};moves={}
    for i,r in records.items():
        if i in removed:continue
        if r['kind']=='merged':
            data=r['data'];sources=[s for s in data['sources'] if s not in removed and s in records]
            children=[c for c in data.get('children',data['sources']) if c not in removed and c in records]
            if sources!=data['sources'] or children!=data.get('children',data['sources']):
                updates[i]=dict(data,sources=sources,children=children)
        parent=r.get('folder','')
        if parent in removed:
            seen=set()
            while parent in removed and parent not in seen:
                seen.add(parent);parent=records[parent].get('folder','')
            moves[i]=parent if parent not in seen else ''
    return removed,updates,moves

def folder_options(records):
    """Stable, readable paths for the destination picker, including root."""
    out=[('','History root')]
    # Index parent links once; a folder has only one parent. Disconnected
    # or cyclic folders remain excluded from the destination picker.
    children={}
    for i,r in records.items():
        if r['kind']=='folder':children.setdefault(r.get('folder',''),[]).append(i)
    for ids in children.values():ids.sort(key=lambda i:(records[i]['name'].casefold(),i))
    seen={''};stack=[(i,'') for i in reversed(children.get('',[]))]
    while stack:
        i,path=stack.pop()
        if i in seen:continue
        seen.add(i);label=path+records[i]['name'];out.append((i,label))
        stack.extend((child,label+' / ') for child in reversed(children.get(i,[])))
    return out
