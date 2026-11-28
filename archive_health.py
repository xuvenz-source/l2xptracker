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

def inspect_archive(path):
    issues=Counter();counts=Counter()
    with closing(read_only(path)) as db:
        db.execute('BEGIN')
        if any(row[0]!='ok' for row in db.execute('PRAGMA quick_check')):
            issues['sqlite_integrity']=1
            return dict(ok=False,counts=dict(counts),issues=dict(issues))
        sessions={};groups={}
        for key,kind,raw in db.execute('SELECT id,kind,data FROM sessions'):
            counts['sessions']+=1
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
                elif any(not isinstance(e,(list,tuple)) or len(e)!=7 or not isinstance(e[2],str) or not isinstance(e[3],str)
                         or any(x is not None and type(x) is not int for x in e[4:6]) for e in data['events']):
                    issues['invalid_event_shape']+=1
            else:issues['unknown_session_kind']+=1
        folders=dict(db.execute('SELECT id,parent FROM folders'))
        counts['folders']=len(folders)
        issues['id_collision']=len(sessions.keys()&folders.keys())
        issues['invalid_folder_parent']=sum(bool(p) and p not in folders for p in folders.values())
        issues['folder_cycle_nodes']=len(cycle_nodes(folders))
        for key,parent in db.execute('SELECT id,folder FROM folder_placements'):
            if key not in sessions or (parent and parent not in folders):issues['invalid_placement']+=1
        destination=db.execute("SELECT value FROM history_preferences WHERE key='destination'").fetchone()
        if destination and destination[0] and destination[0] not in folders:issues['invalid_default_folder']+=1
        edges={}
        for key,data in groups.items():
            sources=data.get('sources')
            if not isinstance(sources,list) or not sources or any(not isinstance(s,str) for s in sources):
                issues['invalid_group_sources']+=1;continue
            if len(sources)!=len(set(sources)):issues['duplicate_group_sources']+=1
            if any(sessions.get(s)!='original' for s in sources):issues['missing_or_invalid_source']+=1
            children=data.get('children',sources)
            if not isinstance(children,list) or any(not isinstance(c,str) for c in children):
                issues['invalid_group_children']+=1;continue
            if len(children)!=len(set(children)):issues['duplicate_group_children']+=1
            edges[key]=[c for c in children if c in groups]
            for child in children:
                child_sources=groups.get(child,{}).get('sources') if child in groups else [child] if sessions.get(child)=='original' else None
                if not isinstance(child_sources,list) or any(not isinstance(c,str) for c in child_sources) or not set(child_sources)<=set(sources):
                    issues['invalid_group_child_reference']+=1
        issues['group_cycle_back_targets']=len(group_cycles(edges))
    issues={k:v for k,v in issues.items() if v}
    return dict(ok=not issues,counts=dict(counts),issues=issues)

def backup_archive(source,destination):
    """Export a checked snapshot without overwriting any existing file."""
    source=Path(source).resolve();destination=Path(destination).resolve()
    if source==destination:raise ValueError('Choose a different file from the live archive.')
    if destination.exists():raise FileExistsError('Choose a new backup filename.')
    # SQLite's backup API handles committed WAL pages and concurrent readers.
    # Stage and validate before creating the user-visible destination.
    fd,tmp=tempfile.mkstemp(prefix='.l2-history-',suffix='.sqlite3',dir=destination.parent)
    os.close(fd);temp=Path(tmp);created=False
    try:
        with closing(read_only(source)) as src,closing(sqlite3.connect(temp)) as dst:
            src.backup(dst,pages=128,sleep=.02)
            if list(dst.execute('PRAGMA quick_check'))!=[('ok',)]:
                raise ValueError('Backup failed SQLite integrity check.')
        with temp.open('rb') as src,destination.open('xb') as dst:
            created=True;shutil.copyfileobj(src,dst,1024*1024);dst.flush();os.fsync(dst.fileno())
        return destination
    except Exception:
        if created:destination.unlink(missing_ok=True)
        raise
    finally:temp.unlink(missing_ok=True)
