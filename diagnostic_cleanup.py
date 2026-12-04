"""Conservative, explicitly confirmed cleanup of tracker-generated diagnostic ZIPs."""
from dataclasses import dataclass
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json,re,stat,zipfile,zlib

RETENTION_DAYS=30
MANIFEST_LIMIT=2*1024*1024
MEMBER_LIMIT=1024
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

def verified_manifest(path,entry):
    """Recognize existing export layouts without extracting chat images.

    This is a bounded format/provenance check, not authentication or a
    complete ZIP integrity scan. Unknown or damaged manifests stay put.
    """
    try:
        with zipfile.ZipFile(path) as archive:
            members=archive.infolist()
            if len(members)>MEMBER_LIMIT:return False
            names={m.filename for m in members}
            if len(names)!=len(members) or 'manifest.json' not in names:return False
            info=archive.getinfo('manifest.json')
            if (info.file_size>MANIFEST_LIMIT or info.flag_bits&1
                    or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)):return False
            with archive.open(info) as source:
                raw=source.read(MANIFEST_LIMIT+1)
            if len(raw)>MANIFEST_LIMIT:return False
            manifest=json.loads(raw)
            if not isinstance(manifest,dict) or not isinstance(manifest.get('version'),str) or not re.fullmatch(r'[0-9]+\.[0-9]+(?:\.[0-9]+)?',manifest['version']):return False
            samples=manifest.get('samples')
            if not isinstance(samples,list) or 'context' not in manifest:return False
            expected={'manifest.json'}
            if manifest['context'] is not None:
                if not isinstance(manifest['context'],dict):return False
                expected.add('latest-queued-chat.png')
            for i,sample in enumerate(samples,1):
                folder=f'row-{i:02d}'
                if not isinstance(sample,dict) or sample.get('folder')!=folder or not isinstance(sample.get('text'),str) or not isinstance(sample.get('passes'),list):return False
                expected.add(folder+'/raw.png')
                for j,p in enumerate(sample['passes'],1):
                    image=f'ocr-{j:02d}.png'
                    if not isinstance(p,dict) or p.get('image')!=image:return False
                    expected.add(folder+'/'+image)
            if entry.kind=='l2-diagnostic-bundle':
                scope=manifest.get('bundle')
                if not isinstance(scope,dict) or scope.get('kind')!='full_diagnostic_bundle' or 'snapshot' in manifest:return False
                expected.add('l2-tahoma-diagnostics.json')
                if 'l2-resource-diagnostics.json' in names:expected.add('l2-resource-diagnostics.json')
                stamp=scope.get('created_at')
            elif entry.kind=='l2-evidence-snapshot':
                scope=manifest.get('snapshot')
                if not isinstance(scope,dict) or scope.get('kind')!='recent_evidence_snapshot' or 'bundle' in manifest or manifest['context'] is not None:return False
                if 'l2-resource-diagnostics.json' in names:expected.add('l2-resource-diagnostics.json')
                stamp=scope.get('window_end')
            else:
                if 'bundle' in manifest or 'snapshot' in manifest or not samples:return False
                stamp=None
            if entry.kind!='l2-ocr-evidence':
                if not isinstance(stamp,str) or datetime.fromisoformat(stamp)!=entry.created:return False
            return names==expected
    except (OSError,ValueError,TypeError,RuntimeError,NotImplementedError,zipfile.BadZipFile,zlib.error,EOFError,OverflowError,RecursionError):
        return False

def cleanup_candidates(directory,*,now=None):
    """Keep newest per type; both embedded UTC date and modification time must be old."""
    directory=ordinary_folder(directory)
    now=now if now is not None else datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Cleanup time must be timezone-aware.')
    cutoff=now-timedelta(days=RETENTION_DAYS)
    entries=[]
    for path in directory.iterdir():
        entry=inspect_entry(path)
        if entry is not None:entries.append(entry)
    # Find the newest recognized archive for each type first. After that,
    # young or recently modified files cannot be deleted, so do not open
    # their ZIPs merely to rediscover that they are protected.
    newest=set();candidates=[]
    cutoff_ns=cutoff.timestamp()*1e9
    for entry in sorted(entries,key=lambda e:(e.created,e.name),reverse=True):
        old=entry.created<cutoff and entry.mtime_ns<cutoff_ns
        if entry.kind in newest and not old:continue
        path=directory/entry.name
        if inspect_entry(path)!=entry or not verified_manifest(path,entry) or inspect_entry(path)!=entry:continue
        if entry.kind not in newest:
            newest.add(entry.kind)
        elif old:
            candidates.append(entry)
    return tuple(sorted(candidates,key=lambda e:e.name))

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
            if ordinary_folder(directory)!=directory or inspect_entry(path)!=entry or not verified_manifest(path,entry) or inspect_entry(path)!=entry:
                skipped.append(entry.name);continue
            path.unlink()
            removed.append(entry.name)
        except OSError:skipped.append(entry.name)
    return tuple(removed),tuple(skipped)
