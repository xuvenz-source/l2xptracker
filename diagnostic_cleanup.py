"""Conservative, explicitly confirmed cleanup of tracker-generated diagnostic ZIPs."""
from dataclasses import dataclass
from datetime import datetime,timedelta,timezone
from pathlib import Path
import re,stat

RETENTION_DAYS=30
NAME=re.compile(r'(l2-ocr-evidence|l2-diagnostic-bundle|l2-evidence-snapshot)-([0-9]{8}T[0-9]{12}Z)-[0-9a-f]{12}\.zip')

@dataclass(frozen=True)
class CleanupEntry:
    name:str
    size:int
    mtime_ns:int
    identity:tuple
    created:datetime
    kind:str

def ordinary_folder(directory):
    path=Path(directory).absolute()
    if path.is_symlink() or not path.is_dir() or path.resolve()!=path:
        raise OSError('Diagnostics must be an ordinary local folder.')
    return path

def inspect_entry(path):
    match=NAME.fullmatch(path.name)
    if match is None:return None
    try:
        created=datetime.strptime(match[2],'%Y%m%dT%H%M%S%fZ').replace(tzinfo=timezone.utc)
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):return None
    except (OSError,ValueError,OverflowError):return None
    return CleanupEntry(path.name,info.st_size,info.st_mtime_ns,(info.st_dev,info.st_ino,info.st_ctime_ns),created,match[1])

def cleanup_candidates(directory,*,now=None):
    """Keep newest per type; both embedded UTC date and modification time must be old."""
    directory=ordinary_folder(directory)
    now=now if now is not None else datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Cleanup time must be timezone-aware.')
    cutoff=now-timedelta(days=RETENTION_DAYS)
    entries=[entry for p in directory.iterdir() if (entry:=inspect_entry(p)) is not None]
    newest={}
    for entry in sorted(entries,key=lambda e:(e.created,e.name),reverse=True):
        newest.setdefault(entry.kind,entry.name)
    return tuple(e for e in sorted(entries,key=lambda e:e.name)
                 if e.name!=newest[e.kind] and e.created<cutoff and e.mtime_ns<cutoff.timestamp()*1e9)

def remove_confirmed(directory,entries,*,now=None):
    """Only delete unchanged, still-eligible entries from the confirmed preview."""
    directory=ordinary_folder(directory)
    current={e.name:e for e in cleanup_candidates(directory,now=now)}
    removed=[];skipped=[]
    for entry in entries:
        if current.get(entry.name)!=entry:
            skipped.append(entry.name);continue
        path=directory/entry.name
        try:
            if inspect_entry(path)!=entry:
                skipped.append(entry.name);continue
            path.unlink()
            removed.append(entry.name)
        except OSError:skipped.append(entry.name)
    return tuple(removed),tuple(skipped)
