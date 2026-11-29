"""Local archive backups; never modify or automatically restore the source."""
import os
import sqlite3
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing


def valid_snapshot(path):
    try:
        with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db:
            return (db.execute('PRAGMA quick_check').fetchall()==[('ok',)]
                    and bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions'").fetchone()))
    except (sqlite3.Error,OSError):
        return False


def backup_archive(source, directory, keep=7):
    source, directory = Path(source), Path(directory)
    if type(keep) is not int or keep < 1:
        raise ValueError('Keep at least one backup')
    if not source.is_file():
        raise FileNotFoundError(source)
    directory.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.archive-', suffix='.tmp', dir=directory)
    os.close(fd)
    try:
        with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as src:
            with closing(sqlite3.connect(temporary)) as dst:
                src.backup(dst, pages=128, sleep=0.05)
                if dst.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                    raise ValueError('Backup integrity check failed')
                if not dst.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions'").fetchone():
                    raise ValueError('Missing session archive table')
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        target=directory/f'sessions-{stamp}.sqlite3'
        os.replace(temporary,target)
        backups=sorted(directory.glob('sessions-????????T????????????Z.sqlite3'),reverse=True)
        healthy=[path for path in backups if valid_snapshot(path)]
        for old in healthy[keep:]:
            try: old.unlink()
            except OSError: pass
        return target
    finally:
        try: os.unlink(temporary)
        except FileNotFoundError: pass


def daily_backup(source, directory, keep=7):
    """Create at most one scheduled backup per UTC calendar day."""
    directory=Path(directory)
    today=datetime.now(timezone.utc).strftime('%Y%m%d')
    for existing in directory.glob(f'sessions-{today}T????????????Z.sqlite3'):
        if valid_snapshot(existing):
            return None
    return backup_archive(source,directory,keep)


def restore_archive(source, backup, recovery_directory):
    from archive_lock import archive_lock
    with archive_lock(source):
        return _restore_archive(source, backup, recovery_directory)


def _restore_archive(source, backup, recovery_directory):
    """Restore via SQLite transaction, retaining a verified pre-restore snapshot.

    Caller must stop tracking and exclude all other application writers.
    Recovery snapshots use a separate directory from routine retention.
    """
    source, backup = Path(source), Path(backup)
    if not source.is_file() or not backup.is_file():
        raise FileNotFoundError('Current archive or selected backup is missing')
    if source.samefile(backup):
        raise ValueError('Cannot restore the archive onto itself')
    required={
        'sessions':('id','name','kind','data'),
        'folders':('id','name','parent'),
        'folder_placements':('id','folder'),
        'history_preferences':('key','value'),
    }
    with closing(sqlite3.connect(backup.resolve().as_uri()+'?mode=ro',uri=True)) as candidate:
        candidate.execute('BEGIN')
        if candidate.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:
            raise ValueError('Selected backup failed integrity verification')
        tables={row[0] for row in candidate.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not required.keys() <= tables:
            raise ValueError('Selected backup is not a complete session archive')
        for table, columns in required.items():
            actual=tuple(row[1] for row in candidate.execute(f'PRAGMA table_info({table})'))
            if actual != columns:
                raise ValueError(f'Incompatible archive schema: {table}')
        import json
        for identifier, kind, data in candidate.execute('SELECT id,kind,data FROM sessions'):
            if not isinstance(identifier,str) or not identifier.strip():
                raise ValueError('Invalid session identifier')
            if kind not in ('original','merged'):
                raise ValueError('Invalid session kind')
            payload=json.loads(data)
            if not isinstance(payload,dict):
                raise ValueError('Invalid session payload')
            if kind=='merged' and (not isinstance(payload.get('sources'),list) or any(not isinstance(item,str) or not item for item in payload['sources'])):
                raise ValueError('Invalid merged session sources')
        if candidate.execute('SELECT id FROM sessions GROUP BY id HAVING COUNT(*)>1 LIMIT 1').fetchone():
            raise ValueError('Duplicate session identifier')
        kinds=dict(candidate.execute('SELECT id,kind FROM sessions'))
        for identifier,data in candidate.execute("SELECT id,data FROM sessions WHERE kind='merged'"):
            payload=json.loads(data)
            sources=payload['sources']
            if not sources or len(set(sources))!=len(sources) or any(kinds.get(s)!='original' for s in sources):
                raise ValueError('Invalid merged session references')
        groups={}
        source_sets={identifier:{identifier} for identifier,kind in kinds.items() if kind=='original'}
        for identifier,data in candidate.execute("SELECT id,data FROM sessions WHERE kind='merged'"):
            payload=json.loads(data)
            source_sets[identifier]=set(payload['sources'])
            children=payload.get('children',payload['sources'])
            if not isinstance(children,list) or any(not isinstance(child,str) for child in children):
                raise ValueError('Invalid merged report children')
            if len(set(children))!=len(children):
                raise ValueError('Duplicate merged report children')
            groups[identifier]=children
        for identifier,children in groups.items():
            if any(child not in source_sets or child==identifier or not source_sets[child]<=source_sets[identifier] for child in children):
                raise ValueError('Invalid merged report hierarchy')
        # Iterative depth-first traversal avoids recursion limits on corrupt input.
        completed=set()
        for identifier in groups:
            active=set()
            stack=[(identifier,False)]
            while stack:
                node,leaving=stack.pop()
                if leaving:
                    active.remove(node)
                    completed.add(node)
                elif node in active:
                    raise ValueError('Circular merged report hierarchy')
                elif node not in completed and node in groups:
                    active.add(node)
                    stack.append((node,True))
                    stack.extend((child,False) for child in groups[node])
        folders={}
        for identifier,name,parent in candidate.execute('SELECT id,name,parent FROM folders'):
            if not isinstance(identifier,str) or not identifier or identifier in kinds or identifier in folders:
                raise ValueError('Invalid or duplicate folder identifier')
            if not isinstance(name,str) or not isinstance(parent,str):
                raise ValueError('Invalid folder metadata')
            folders[identifier]=parent
        checked=set()
        for identifier in folders:
            path=set()
            current=identifier
            while current and current not in checked:
                if current in path or current not in folders:
                    raise ValueError('Invalid folder hierarchy')
                path.add(current)
                current=folders[current]
            checked.update(path)
        placed=set()
        for identifier,folder in candidate.execute('SELECT id,folder FROM folder_placements'):
            if identifier not in kinds or identifier in placed or not isinstance(folder,str) or (folder and folder not in folders):
                raise ValueError('Invalid folder placement')
            placed.add(identifier)
        recovery=backup_archive(source,recovery_directory,keep=7)
        with closing(sqlite3.connect(source)) as destination:
            candidate.backup(destination,pages=128,sleep=0.05)
        return recovery


def backup_inventory(directory):
    """Inspect managed snapshots without changing or deleting any files."""
    healthy=damaged=unreadable=total_bytes=0
    latest=None
    for path in sorted(Path(directory).glob('sessions-????????T????????????Z.sqlite3'),reverse=True):
        try:
            total_bytes+=path.stat().st_size
        except OSError:
            unreadable+=1
            continue
        if valid_snapshot(path):
            healthy+=1
            if latest is None:latest=path.name
        else:
            damaged+=1
    return dict(healthy=healthy,damaged_or_unreadable=damaged+unreadable,
                total_bytes=total_bytes,latest=latest)
