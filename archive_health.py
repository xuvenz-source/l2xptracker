"""Read-only archive diagnostics and consistent SQLite backup export.

No automatic repair, schema migration, or upload. Report counts only.
"""
import json,math,os,sqlite3,tempfile,shutil
from collections import Counter
from contextlib import closing
from pathlib import Path

def cycle_nodes(parents):
    """Find nodes on directed cycles without recursive traversal."""
    done=set();cycles=set()
    for root in parents:
        trail=[];positions={};node=root
        while node in parents and node not in done and node not in positions:
            positions[node]=len(trail);trail.append(node);node=parents[node]
        if node in positions:cycles.update(trail[positions[node]:])
        done.update(trail)
    return cycles

def group_cycles(edges):
    """Count back-edge targets in group links, including shared DAGs."""
    done=set();active=set();cycles=set()
    for root in edges:
        if root in done:continue
        active.add(root);stack=[(root,iter(edges[root]))]
        while stack:
            node,children=stack[-1]
            try:child=next(children)
            except StopIteration:
                active.remove(node);done.add(node);stack.pop();continue
            if child in active:cycles.add(child)
            elif child in edges and child not in done:
                active.add(child);stack.append((child,iter(edges[child])))
    return cycles

def read_only(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=5)

# Match the schema created by history.Archive, including the primary keys
# required by its ON CONFLICT statements. SQLite TEXT PRIMARY KEY is nullable
# in legacy rowid tables, so identifiers also require explicit row validation.
SCHEMA={
    'sessions':('id','name','kind','data'),
    'folders':('id','name','parent'),
    'folder_placements':('id','folder'),
    'history_preferences':('key','value'),
}

def schema_issues(db):
    issues=Counter()
    objects={name:kind for name,kind in db.execute("SELECT name,type FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")}
    for table,columns in SCHEMA.items():
        if objects.get(table)!='table':
            issues['missing_archive_table']+=1
            continue
        rows=list(db.execute(f'PRAGMA table_xinfo({table})'))
        if (tuple(row[1] for row in rows)!=columns or
                any(row[2].upper()!='TEXT' or row[5]!=(1 if i==0 else 0)
                    or row[6]!=0 or (i>0 and row[3]!=1)
                    for i,row in enumerate(rows))):
            issues['incompatible_archive_schema']+=1
    if any(kind in ('trigger','view') for kind in objects.values()):
        issues['unexpected_schema_objects']+=1
    return issues

def valid_review_state(data):
    from review import Review
    next_id=data.get('next_review')
    if type(next_id) is not int or next_id<1:return False
    seen=set()
    for row in data['reviews']:
        try:r=Review(**row)
        except TypeError:return False
        if (type(r.id) is not int or not 0<r.id<next_id or r.id in seen
                or not isinstance(r.timestamp,str) or not isinstance(r.text,str)
                or (r.category is not None and not isinstance(r.category,str))
                or any(v is not None and (type(v) is not int or v<0)
                       for v in (r.xp_counted,r.sp_counted))):
            return False
        seen.add(r.id)
        if r.event_index is not None:
            if type(r.event_index) is not int or not 0<=r.event_index<len(data['events']):return False
            event=data['events'][r.event_index]
            if tuple(event[:6])!=(r.timestamp,'xp','You','XP / SP',r.xp_counted,r.sp_counted):return False
    return True

def group_issues(sessions,groups):
    """Reuse referenced group membership; release unreferenced parent sets."""
    issues=Counter();edges={};source_sets={}
    referenced=set()
    # Only nested group links can reuse a membership set across rows.
    # Ordinary original-session children need a single parent set lookup.
    for data in groups.values():
        children=data.get('children',data.get('sources'))
        if isinstance(children,list):
            referenced.update(c for c in children if isinstance(c,str) and c in groups)

    def membership(key):
        if key in source_sets:return source_sets[key]
        sources=groups[key].get('sources')
        if not isinstance(sources,list) or any(not isinstance(s,str) for s in sources):
            result=None
        else:
            # Empty child source lists still fail their own group validation.
            result=set(sources)
        if key in referenced:source_sets[key]=result
        return result

    for key,data in groups.items():
        sources=data.get('sources');source_set=membership(key)
        if source_set is None or not sources:
            issues['invalid_group_sources']+=1;continue
        if len(sources)!=len(source_set):issues['duplicate_group_sources']+=1
        if any(sessions.get(s)!='original' for s in source_set):issues['missing_or_invalid_source']+=1
        children=data.get('children',sources)
        if not isinstance(children,list) or any(not isinstance(c,str) for c in children):
            issues['invalid_group_children']+=1;continue
        if len(children)!=len(set(children)):issues['duplicate_group_children']+=1
        edges[key]=[c for c in children if c in groups]
        for child in children:
            if child in groups:
                child_set=membership(child)
                valid=child_set is not None and child_set<=source_set
            else:
                valid=sessions.get(child)=='original' and child in source_set
            if not valid:issues['invalid_group_child_reference']+=1
    issues['group_cycle_back_targets']=len(group_cycles(edges))
    return issues

def inspect_archive(path):
    issues=Counter();counts=Counter()
    with closing(read_only(path)) as db:
        db.execute('BEGIN')
        if any(row[0]!='ok' for row in db.execute('PRAGMA quick_check')):
            issues['sqlite_integrity']=1
            return dict(ok=False,counts=dict(counts),issues=dict(issues))
        issues.update(schema_issues(db))
        if issues:return dict(ok=False,counts=dict(counts),issues=dict(issues))
        sessions={};groups={}
        for key,name,kind,raw in db.execute('SELECT id,name,kind,data FROM sessions'):
            counts['sessions']+=1
            if not isinstance(key,str) or not key.strip() or not isinstance(name,str) or not name.strip():
                issues['invalid_session_identity']+=1
            sessions[key]=kind
            try:
                data=json.loads(raw)
                if not isinstance(data,dict):raise ValueError()
            except (ValueError,TypeError):
                issues['invalid_session_json']+=1;continue
            if kind=='merged':
                counts['merged']+=1;groups[key]=data
            elif kind=='original':
                counts['original']+=1
                seconds=data.get('seconds')
                if (type(seconds) not in (int,float) or (type(seconds) is float and not math.isfinite(seconds)) or seconds<0
                        or any(not isinstance(data.get(k),list) for k in ('events','raw','reviews'))
                        or any(not isinstance(data.get(k),str) or not data[k] for k in ('start','end'))
                        or type(data.get('gaps')) is not int or data['gaps']<0
                        or type(data.get('complete')) is not bool):
                    issues['invalid_original_shape']+=1
                elif any(not isinstance(e,(list,tuple)) or len(e)!=7
                         or any(not isinstance(e[i],str) for i in (0,1,2,3,6))
                         or any(x is not None and type(x) is not int for x in e[4:6]) for e in data['events']):
                    issues['invalid_event_shape']+=1
                elif not valid_review_state(data):
                    issues['invalid_review_state']+=1
                if 'target_tracking' in data:
                    from target_tracking import validate_tracking
                    try:validate_tracking(data['target_tracking'])
                    except (TypeError,ValueError):issues['invalid_target_tracking']+=1
                if isinstance(data.get('raw'),list) and any(
                        not isinstance(row,list) or len(row)!=3 or any(not isinstance(v,str) for v in row)
                        for row in data['raw']):
                    issues['invalid_raw_shape']+=1
            else:issues['unknown_session_kind']+=1
        folders={}
        for key,name,parent in db.execute('SELECT id,name,parent FROM folders'):
            if not isinstance(key,str) or not key.strip() or not isinstance(name,str) or not name.strip() or not isinstance(parent,str):
                issues['invalid_folder_identity']+=1
            folders[key]=parent
        counts['folders']=len(folders)
        issues['id_collision']=len(sessions.keys()&folders.keys())
        issues['invalid_folder_parent']=sum(bool(p) and p not in folders for p in folders.values())
        issues['folder_cycle_nodes']=len(cycle_nodes(folders))
        for key,parent in db.execute('SELECT id,folder FROM folder_placements'):
            if key not in sessions or (parent and parent not in folders):issues['invalid_placement']+=1
        destination=db.execute("SELECT value FROM history_preferences WHERE key='destination'").fetchone()
        if destination and destination[0] and destination[0] not in folders:issues['invalid_default_folder']+=1
        issues.update(group_issues(sessions,groups))
    issues={k:v for k,v in issues.items() if v}
    return dict(ok=not issues,counts=dict(counts),issues=issues)

SIDECAR_SUFFIXES=('-wal','-shm','-journal')


def sqlite_sidecars(path):
    """Return sidecar names even if they are dangling links.

    Do not assume an apparently missing or empty WAL is safe to remove.
    Other filesystem errors propagate, so callers can fail conservatively.
    """
    found=[]
    for suffix in SIDECAR_SUFFIXES:
        candidate=Path(str(path)+suffix)
        try:candidate.lstat()
        except FileNotFoundError:continue
        found.append(candidate)
    return found


def _snapshot_into_empty_file(source,path):
    """Write a checked SQLite snapshot into a caller-owned empty staging file."""
    with closing(read_only(source)) as src,closing(sqlite3.connect(path)) as dst:
        src.backup(dst,pages=128,sleep=.02)
        # A backup inherits the source's journal mode. A standalone file
        # must not depend on a WAL or create sidecars on read-only inspection.
        # Change only the private destination, never the live source.
        if dst.execute('PRAGMA journal_mode=DELETE').fetchone()!=('delete',):
            raise ValueError('Backup could not be converted to a standalone SQLite file.')
        if list(dst.execute('PRAGMA quick_check'))!=[('ok',)]:
            raise ValueError('Backup failed SQLite integrity check.')


def backup_archive(source,destination):
    """Export a checked snapshot without overwriting any existing file."""
    source=Path(source).resolve()
    requested=Path(destination)
    if requested.is_symlink():raise FileExistsError('Choose a new backup filename, not a link.')
    destination=requested.resolve()
    if source==destination or destination in [Path(str(source)+suffix) for suffix in SIDECAR_SUFFIXES]:
        raise ValueError('Choose a different file from the live archive and its SQLite sidecars.')
    if destination.exists():raise FileExistsError('Choose a new backup filename.')
    if sqlite_sidecars(destination):raise ValueError('Choose a backup filename without existing SQLite sidecars.')
    # SQLite's backup API handles committed WAL pages and concurrent readers.
    # Stage and validate before creating the user-visible destination.
    fd,tmp=tempfile.mkstemp(prefix='.l2-history-',suffix='.sqlite3',dir=destination.parent)
    os.close(fd);temp=Path(tmp);created=False
    try:
        _snapshot_into_empty_file(source,temp)
        if sqlite_sidecars(destination):raise ValueError('Backup destination now has SQLite sidecars.')
        with temp.open('rb') as src,destination.open('xb') as dst:
            created=True;shutil.copyfileobj(src,dst,1024*1024);dst.flush();os.fsync(dst.fileno())
        return destination
    except Exception:
        if created:destination.unlink(missing_ok=True)
        raise
    finally:temp.unlink(missing_ok=True)
