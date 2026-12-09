"""Opt-in local target-frame evidence; no uploads or desktop screenshots.

Samples are bounded raw RGB crops, encoded only on explicit export. Labels
are supplied independently by the reviewer, never by the recognizer.
"""
import hashlib,io,json,os,tempfile,zipfile,threading
from collections import deque,Counter
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
from PIL import Image
from target_tracking import canonical,_name_view
from diagnostic_json import strict_loads

MAX_SAMPLES=32
RECENT_RESERVE=8
MAX_BYTES=8*1024*1024
MAX_FRAME_PIXELS=1024*256
MAX_CONTAINER_BYTES=128*1024*1024
SCHEMA=1


class TargetEvidence:
    def __init__(self,*,diverse=False,preserve_frame_variants=False):
        self.diverse=bool(diverse)
        self.preserve_frame_variants=bool(preserve_frame_variants) and self.diverse
        self.lock=threading.Lock()
        self.clear()

    def clear(self):
        with self.lock:
            self.entries=deque()
            self.identities={}
            self.recorded_at={}
            self.duplicate_evictions=0
            self.frame_duplicate_evictions=0
            self.frame_identities={}
            self.bytes=0
            self.sequence=0
            self.dropped=0

    def record(self,captured,frame,region):
        """Validate, detach, then store one frame."""
        prepared=self._prepare(captured,frame,region)
        return False if prepared is None else self._publish(prepared)

    def _prepare(self,captured,frame,region):
        """Private preparation; no mutation, copying/hashing outside policy locks."""

        if (not isinstance(frame,np.ndarray) or frame.dtype!=np.uint8
                or frame.ndim!=3 or frame.shape[2]!=3
                or not 7<=frame.shape[0]<=256 or not 12<=frame.shape[1]<=1024
                or frame.shape[0]*frame.shape[1]>MAX_FRAME_PIXELS):
            return None
        try:
            captured=canonical(captured)
            crop=_name_view(frame,region)
            if crop is None:return None
        except (TypeError,ValueError):return None
        data=frame.tobytes()
        meta=dict(captured=captured,width=frame.shape[1],
                  height=frame.shape[0],name={k:region[k] for k in ('left','top','width','height')},
                  sha256=hashlib.sha256(data).hexdigest())
        identity=(crop.shape,hashlib.sha256(crop.tobytes()).digest()) if self.diverse else None
        return meta,data,identity

    def _publish(self,prepared):
        """Commit an internally prepared sample; caller may hold revision lock."""
        meta,data,identity=prepared
        with self.lock:
            self.sequence+=1;meta=dict(meta,id=self.sequence)
            self.recorded_at[self.sequence]=datetime.now(timezone.utc).isoformat()
            if self.diverse:self.identities[self.sequence]=identity
            if self.preserve_frame_variants:
                # Reuse the full RGB hash already required by the manifest.
                self.frame_identities[self.sequence]=(identity,meta['width'],meta['height'],meta['sha256'])
            self.entries.append((meta,data));self.bytes+=len(data)
            while len(self.entries)>MAX_SAMPLES or self.bytes>MAX_BYTES:
                self._evict()
        return True

    def _evict(self):
        """Keep a recent tail; preferentially evict redundant older name crops.

        Caller holds lock. Exact native name pixels only, never a guessed
        enemy identity or perceptual match. Optionally prefer an exact
        full-frame duplicate within that class before a name-only duplicate.
        With all unique crops, use FIFO.
        Under the byte cap the recent reserve may necessarily shrink.
        """
        index=0
        if self.diverse:
            counts=Counter(self.identities.values())
            frames=Counter(self.frame_identities.values()) if self.preserve_frame_variants else None
            duplicate=None
            for i,(meta,_) in enumerate(self.entries):
                if i>=len(self.entries)-RECENT_RESERVE:break
                key=meta['id']
                if counts[self.identities[key]]<=1:continue
                if duplicate is None:duplicate=i
                # Prefer an exact repeated whole frame over a distinct
                # frame with the same name crop (e.g. bar progression).
                if frames is not None and frames[self.frame_identities[key]]>1:
                    duplicate=i;self.frame_duplicate_evictions+=1;break
                if frames is None:break
            if duplicate is not None:
                index=duplicate;self.duplicate_evictions+=1
        meta,old=self.entries[index]
        del self.entries[index]
        self.identities.pop(meta['id'],None)
        self.frame_identities.pop(meta['id'],None)
        self.recorded_at.pop(meta['id'],None)
        self.bytes-=len(old);self.dropped+=1

    def snapshot(self,*,predicate=None):
        from copy import deepcopy
        with self.lock:
            entries=[entry for entry in self.entries if predicate is None or predicate(self.recorded_at[entry[0]['id']])];dropped=self.dropped
        return dict(schema=SCHEMA,dropped=dropped,samples=deepcopy(entries))

    def count(self):
        with self.lock:return len(self.entries)

    def summary(self):
        with self.lock:
            result=dict(retained=len(self.entries),raw_bytes=self.bytes,dropped=self.dropped)
            if self.diverse:result.update(unique_name_crops=len(set(self.identities.values())),duplicate_evictions=self.duplicate_evictions)
            if self.preserve_frame_variants:result.update(unique_frame_variants=len(set(self.frame_identities.values())),
                frame_duplicate_evictions=self.frame_duplicate_evictions)
            return result

    def export(self,path):
        write_evidence(path,self.snapshot())


def write_evidence(path,snapshot):
    """Atomic export of a detached snapshot. No private session/settings data."""
    path=Path(path)
    fd,tmp=tempfile.mkstemp(prefix='.target-evidence-',suffix='.tmp',dir=path.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED) as z:
            write_members(z,snapshot)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None:raise OSError('Target evidence integrity check failed')
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return path,None


def write_members(z,snapshot):
    manifest=dict(schema=SCHEMA,dropped=snapshot['dropped'],samples=[])
    for meta,data in snapshot['samples']:
        filename=f"frame-{meta['id']:06d}.png"
        image=Image.frombytes('RGB',(meta['width'],meta['height']),data)
        out=io.BytesIO();image.save(out,format='PNG',compress_level=3)
        # PNG is already compressed; do not deflate it a second time.
        z.writestr(filename,out.getvalue(),compress_type=zipfile.ZIP_STORED)
        manifest['samples'].append(dict(meta,file=filename))
    z.writestr('manifest.json',json.dumps(manifest,indent=2))


def evidence_zip_bytes(snapshot):
    """Bounded embedded ZIP; encoded only by the export worker."""
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        write_members(z,snapshot)
    return out.getvalue()


def check_archive_size(source,limit):
    """Bound ZIP metadata work before opening or hashing an archive."""
    if hasattr(source,'seek'):
        position=source.tell()
        try:
            source.seek(0,os.SEEK_END);size=source.tell()
        finally:source.seek(position)
    else:size=Path(source).stat().st_size
    if not 0<size<=limit:raise ValueError('Unsupported target evidence archive size')


def read_bundle_evidence(path):
    """Read only the explicitly named nested component, never extract."""
    check_archive_size(path,MAX_CONTAINER_BYTES)
    with zipfile.ZipFile(path) as outer:
        infos=outer.infolist()
        if len(infos)>1024 or len({i.filename for i in infos})!=len(infos):
            raise ValueError('Unexpected or duplicate diagnostic archive members')
        matches=[i for i in outer.infolist() if i.filename=='target-evidence.zip']
        if len(matches)!=1 or matches[0].file_size>2*MAX_BYTES:
            raise ValueError('Missing, duplicate or oversized target evidence component')
        return read_evidence(io.BytesIO(outer.read(matches[0])))


def read_evidence(path):
    """Strict bounded replay input, no extraction, no implicit trust in ZIP."""
    check_archive_size(path,2*MAX_BYTES)
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>MAX_SAMPLES+1 or len({i.filename for i in infos})!=len(infos):
            raise ValueError('Unexpected target evidence members')
        if any(i.file_size>MAX_BYTES for i in infos):
            raise ValueError('Target evidence member too large')
        if sum(i.file_size for i in infos)>2*MAX_BYTES:
            raise ValueError('Target evidence archive too large')
        names={i.filename for i in infos}
        if 'manifest.json' not in names or z.getinfo('manifest.json').file_size>64*1024:
            raise ValueError('Missing or oversized target evidence manifest')
        manifest=strict_loads(z.read('manifest.json'))
        if (not isinstance(manifest,dict) or set(manifest)!={'schema','dropped','samples'}
                or type(manifest['schema']) is not int or manifest['schema']!=SCHEMA
                or type(manifest['dropped']) is not int or manifest['dropped']<0
                or not isinstance(manifest['samples'],list) or len(manifest['samples'])>MAX_SAMPLES):
            raise ValueError('Invalid target evidence manifest')
        seen={'manifest.json'};previous=0;total=0;samples=[]
        for meta in manifest['samples']:
            if (not isinstance(meta,dict) or set(meta)!={'id','captured','width','height','name','sha256','file'}
                    or type(meta['id']) is not int or not previous<meta['id']<=10**12):
                raise ValueError('Invalid target evidence sample')
            previous=meta['id']
            filename=f"frame-{previous:06d}.png"
            w,h=meta['width'],meta['height']
            if (meta['file']!=filename or filename in seen or filename not in names
                    or type(w) is not int or type(h) is not int
                    or not 12<=w<=1024 or not 7<=h<=256):
                raise ValueError('Invalid target evidence dimensions or file')
            total+=w*h*3
            if total>MAX_BYTES:raise ValueError('Decoded target evidence too large')
            canonical(meta['captured'])
            with Image.open(io.BytesIO(z.read(filename))) as image:
                if image.format!='PNG' or image.mode!='RGB' or image.size!=(w,h):
                    raise ValueError('Invalid target evidence image')
                frame=np.asarray(image).copy()
            if hashlib.sha256(frame.tobytes()).hexdigest()!=meta['sha256']:
                raise ValueError('Target frame digest mismatch')
            if _name_view(frame,meta['name']) is None:
                raise ValueError('Invalid target name crop')
            seen.add(filename);samples.append((meta,frame))
        if seen!=names:raise ValueError('Unexpected target evidence file')
        return samples
