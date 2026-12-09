"""Conservative, explicitly confirmed cleanup of tracker-generated diagnostic ZIPs."""
from dataclasses import dataclass
from datetime import datetime,timedelta,timezone
from pathlib import Path
import io,re,stat,zipfile,zlib
from diagnostic_json import strict_loads

RETENTION_DAYS=30
MANIFEST_LIMIT=2*1024*1024
MEMBER_LIMIT=1024
TARGET_COMPONENT_LIMIT=16*1024*1024
VITAL_COMPONENT_LIMIT=8*1024*1024
ARCHIVE_LIMIT=128*1024*1024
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

def _bounded_member(archive,name,limit):
    info=archive.getinfo(name)
    if (not 0<info.file_size<=limit or info.flag_bits&1
            or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)):
        raise ValueError('Unsupported diagnostic component')
    with archive.open(info) as source:raw=source.read(limit+1)
    if len(raw)!=info.file_size:raise ValueError('Invalid diagnostic component size')
    return raw

def _count(scope,key,maximum):
    counts=scope.get('counts',{})
    if not isinstance(counts,dict):raise ValueError('Invalid component counts')
    n=counts.get(key,0)
    if type(n) is not int or not 0<=n<=maximum:raise ValueError('Invalid component count')
    return n

def _target_component(archive,scope,expected):
    count=_count(scope,'target_samples',32)
    if not count:return
    name='target-evidence.zip'
    if scope.get('kind')=='full_diagnostic_bundle':
        components=scope.get('components')
        if not isinstance(components,dict) or components.get('target_evidence')!=name:
            raise ValueError('Unrecognized target component declaration')
    # Only inspect the bounded nested manifest and member names; do not
    # decode any image or infer that captured pixels are authentic.
    with zipfile.ZipFile(io.BytesIO(_bounded_member(archive,name,TARGET_COMPONENT_LIMIT))) as nested:
        members=nested.infolist()
        names={m.filename for m in members}
        if len(members)!=count+1 or len(names)!=len(members):raise ValueError('Invalid target members')
        manifest=strict_loads(_bounded_member(nested,'manifest.json',64*1024))
        if (not isinstance(manifest,dict) or set(manifest)!={'schema','dropped','samples'}
                or type(manifest.get('dropped')) is not int or manifest['dropped']<0
                or type(manifest.get('schema')) is not int
                or manifest['schema']!=1 or not isinstance(manifest.get('samples'),list)
                or len(manifest['samples'])!=count):raise ValueError('Invalid nested target manifest')
        files={'manifest.json'};previous=0;decoded_bytes=0
        for sample in manifest['samples']:
            if not isinstance(sample,dict) or set(sample)!={'id','captured','width','height','name','sha256','file'}:
                raise ValueError('Invalid target sample')
            i=sample.get('id')
            if type(i) is not int or not previous<i<=10**12:raise ValueError('Invalid target sample ID')
            previous=i;filename=f'frame-{i:06d}.png'
            if sample.get('file')!=filename:raise ValueError('Invalid target filename')
            w,h=sample['width'],sample['height']
            if type(w) is not int or type(h) is not int or not 12<=w<=1024 or not 7<=h<=256:
                raise ValueError('Invalid target dimensions')
            decoded_bytes+=w*h*3
            if decoded_bytes>8*1024*1024:raise ValueError('Target byte budget exceeded')
            if not isinstance(sample['sha256'],str) or not re.fullmatch('[0-9a-f]{64}',sample['sha256']):
                raise ValueError('Invalid target digest')
            captured=sample['captured']
            if not isinstance(captured,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?',captured):
                raise ValueError('Invalid target timestamp')
            datetime.fromisoformat(captured)
            region=sample['name']
            if not isinstance(region,dict) or set(region)!={'left','top','width','height'}:
                raise ValueError('Invalid target crop')
            x,y,a,b=(region[k] for k in ('left','top','width','height'))
            if (any(type(v) is not int for v in (x,y,a,b)) or min(x,y)<0
                    or not 12<=a<=512 or not 7<=b<=32 or x+a>w or y+b>h):
                raise ValueError('Invalid target crop geometry')
            info=nested.getinfo(filename)
            if (not 0<info.file_size<=8*1024*1024 or info.flag_bits&1
                    or info.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)):
                raise ValueError('Unsupported target image member')
            files.add(filename)
        if files!=names:raise ValueError('Unexpected target file')
    expected.add(name)

def _snapshot_vitals(archive,scope,expected):
    count=_count(scope,'vital_observations',4096)
    if not count:return
    name='l2-vital-evidence.json'
    report=strict_loads(_bounded_member(archive,name,VITAL_COMPONENT_LIMIT))
    if (not isinstance(report,dict) or type(report.get('schema')) is not int or report['schema']!=1
            or type(report.get('retained_observations')) is not int
            or report['retained_observations']!=count
            or report.get('window_start')!=scope.get('window_start')
            or report.get('window_end')!=scope.get('window_end')):
        raise ValueError('Invalid vital snapshot declaration')
    total=0
    for key in ('native_misses','missing_fill','success_controls'):
        bars=report.get(key,{})
        if not isinstance(bars,dict) or set(bars)-{'hp','mp'}:raise ValueError('Invalid vital snapshot bars')
        for rows in bars.values():
            if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):
                raise ValueError('Invalid vital snapshot observations')
            total+=len(rows)
    if total!=count:raise ValueError('Vital snapshot count mismatch')
    expected.add(name)

def verified_manifest(path,entry):
    """Recognize existing export layouts without extracting chat images.

    This is a bounded format/provenance check, not authentication or a
    complete ZIP integrity scan. Unknown or damaged manifests stay put.
    """
    try:
        if not 0<path.stat().st_size<=ARCHIVE_LIMIT:return False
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
            manifest=strict_loads(raw)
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
                _target_component(archive,scope,expected)
                stamp=scope.get('created_at')
            elif entry.kind=='l2-evidence-snapshot':
                scope=manifest.get('snapshot')
                if not isinstance(scope,dict) or scope.get('kind')!='recent_evidence_snapshot' or 'bundle' in manifest or manifest['context'] is not None:return False
                if 'l2-resource-diagnostics.json' in names:expected.add('l2-resource-diagnostics.json')
                _target_component(archive,scope,expected)
                _snapshot_vitals(archive,scope,expected)
                stamp=scope.get('window_end')
            else:
                if 'bundle' in manifest or 'snapshot' in manifest or not samples:return False
                stamp=None
            if entry.kind!='l2-ocr-evidence':
                if not isinstance(stamp,str) or datetime.fromisoformat(stamp)!=entry.created:return False
            return names==expected
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,NotImplementedError,zipfile.BadZipFile,zlib.error,EOFError,OverflowError,RecursionError):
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
