"""Opt-in bounded local evidence; automatic local export after session drain."""
import io,json,threading,zipfile,os,sys,tempfile,uuid
from datetime import datetime, timezone
from pathlib import Path
from collections import deque,OrderedDict
from PIL import Image
from version import VERSION
from performance_stats import performance
from consumable_overlap_audit import ConsumableOverlapAudit
from consumable_flow_audit import ConsumableFlowAudit
from consumable_transition_trace import ConsumableTransitionTrace

# Stable identifiers for the actual prepared OCR inputs, not recognition votes.
LINE_PROFILE='line_psm7_pad8x12_scale4'
NUMERIC_PROFILE='digits_psm8_pad6x8_scale6'
OCR_PASS_PROFILES=(LINE_PROFILE,NUMERIC_PROFILE)

def evidence_directory_path():
    """Canonical portable export location without creating or opening it."""
    root=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent
    return root/'diagnostics'

def evidence_directory():
    folder=evidence_directory_path()
    if folder.is_symlink() or (folder.exists() and (not folder.is_dir() or folder.resolve()!=folder)):
        raise OSError('Diagnostics must be an ordinary local folder.')
    folder.mkdir(exist_ok=True)
    return folder

def png(image,*,compress_level=3):
    # Lossless; favor worker latency over a slightly smaller diagnostic file.
    out=io.BytesIO()
    image.save(out,format='PNG',compress_level=compress_level)
    return out.getvalue()

def capture_batch_provenance(segments):
    """Serialize only fixed, bounded geometry fields; no images or names.

    Segments describe physical input rows, not the exact sample position
    within a multi-row job. A held wrapped prefix keeps its own context.
    """
    try:
        result=[]
        if not 1<=len(segments)<=2:return None
        for count,context in segments:
            if type(count) is not int or not 1<=count<=100000:return None
            if context is None:
                result.append(dict(physical_rows=count,geometry=None));continue
            stamp,configured,alignment,clipped,h,w=context
            if not isinstance(stamp,str) or len(stamp)>32 or datetime.fromisoformat(stamp).tzinfo is not None:return None
            p,phase,confident=alignment
            if (type(configured) is not int or not 10<=configured<=40
                    or type(p) is not int or not 10<=p<=40 or type(phase) is not int or not 0<=phase<p
                    or type(confident) is not bool or type(clipped) is not bool
                    or type(h) is not int or type(w) is not int or min(h,w)<1 or h*w>1000000):return None
            result.append(dict(physical_rows=count,captured=stamp,configured_pitch=configured,
                alignment=list(alignment),bottom_clipped=clipped,height=h,width=w))
        return result
    except (TypeError,ValueError,OverflowError):return None


class BatchEvidence:
    """Narrow recording adapter; cannot change recognition or other jobs."""
    def __init__(self,collector,segments):
        self.collector=collector
        self.provenance=capture_batch_provenance(segments)
        self.consumable_flow=getattr(collector,'consumable_flow',None)

    def record(self,*args,**kwargs):
        self.collector.record(*args,**kwargs,capture_batch=self.provenance)


class OcrEvidence:
    def __init__(self):
        self.lock=threading.Lock()
        self.failures=deque(maxlen=12);self.successes=deque(maxlen=4)
        # Separate accepted OCR loot evidence, including party drops.
        # Keep one latest example per distinct parsed claim, not a flood
        # of identical drops that evicts other names and quantities.
        self.accepted_items=OrderedDict()
        self.accepted_adena=OrderedDict()
        self.native_adena=OrderedDict()
        # Keep scarce Sweeper evidence independent of frequent ordinary loot.
        self.sweeper_items=OrderedDict()
        self.sweeper_reviews=deque(maxlen=4)
        self.context=None
        self.native_comparison=None
        self.alignment_history=deque(maxlen=64)
        self.alignment_observations=0
        self.consumable_overlap=ConsumableOverlapAudit()
        self.consumable_flow=ConsumableFlowAudit()
        self.consumable_transition_trace=ConsumableTransitionTrace()

    def record_native_comparison(self,previous,current,alignment,reason,shift):
        """Opt-in bounded replay pair, not OCR rows or verified reward evidence."""
        try:
            if reason not in ('unresolved_overlap','ambiguous_positive','tolerated_positive'):return
            if (previous.shape!=current.shape or current.ndim!=3 or current.shape[2]!=3
                    or str(previous.dtype)!='uint8' or str(current.dtype)!='uint8'
                    or not 0<current.shape[0]*current.shape[1]<=1000000):return
            p,phase,confident=alignment
            if type(p) is not int or not 10<=p<=40 or type(phase) is not int or not 0<=phase<p or confident is not True:return
            if reason=='unresolved_overlap':
                if shift is not None:return
            elif type(shift) is not int or not 0<shift<current.shape[0]//p:return
            with self.lock:
                # Preserve the more useful positive-scroll example over a
                # later unresolved comparison. At most two selected crops.
                if self.native_comparison is not None and reason=='unresolved_overlap' and self.native_comparison[3]['reason']!='unresolved_overlap':return
                self.native_comparison=(previous.tobytes(),current.tobytes(),
                    (current.shape[1],current.shape[0]),
                    dict(alignment=list(alignment),reason=reason,shift=shift,
                         scope='Native chat overlap comparison; not verified new messages.'))
        except Exception:pass

    def native_comparison_snapshot(self):
        with self.lock:
            from copy import deepcopy
            return deepcopy(self.native_comparison)

    def record_alignment(self,configured,measured,adopted,clipped,shape):
        """Bounded transitions of revision-accepted lattice measurements.

        No pixels, text, target identity or assumed correspondence to OCR
        rows. Repeated consecutive measurements share one history entry.
        """
        try:
            h,w=shape
            if type(configured) is not int or not 10<=configured<=40 or type(h) is not int or type(w) is not int or min(h,w)<1 or h*w>1000000:return
            for pitch,phase,confidence in (measured,adopted):
                if type(pitch) is not int or not 10<=pitch<=40 or type(phase) is not int or not 0<=phase<pitch or type(confidence) is not bool:return
            key=(configured,tuple(measured),tuple(adopted),bool(clipped),int(h),int(w))
            with self.lock:
                self.alignment_observations+=1
                if self.alignment_history and self.alignment_history[-1][0]==key:
                    self.alignment_history[-1][1]['observations']+=1
                    return
                self.alignment_history.append((key,dict(recorded_at=datetime.now(timezone.utc).isoformat(),
                    configured_pitch=configured,measured=list(measured),adopted=list(adopted),
                    bottom_clipped=bool(clipped),height=int(h),width=int(w),observations=1)))
        except Exception:pass # optional evidence must never interrupt capture

    def alignment_report(self):
        from copy import deepcopy
        with self.lock:
            return dict(scope='Revision-accepted periodic chat lattice measurements; consecutive identical decisions grouped. Not row-level provenance or complete capture history.',
                total_observations=self.alignment_observations,retained_transitions=len(self.alignment_history),
                transitions=deepcopy([entry for _,entry in self.alignment_history]))

    def frame(self,rgb,alignment,pitch):
        # Only the already selected chat region, never the full desktop.
        try:
            # The capture producer supplies uint8 RGB. Store one immutable
            # row-major copy (at most 3 MB), not a view of reusable pixels.
            # Only the last queued frame is exported, so encoding every
            # earlier frame wastes capture-thread time.
            if (rgb.ndim!=3 or rgb.shape[2]!=3 or str(rgb.dtype)!='uint8'
                    or not 0<rgb.shape[0]*rgb.shape[1]<=1000000):return
            with performance.timed('evidence_frame'):
                data=rgb.tobytes()
                size=(rgb.shape[1],rgb.shape[0])
                info=dict(configured_pitch=pitch,alignment=list(alignment) if alignment else None)
                with self.lock:self.context=(data,size,info)
        except Exception:pass
    def record(self,row,group,passes,kind,text,*,accepted_item=None,accepted_adena=None,sweeper=False,row_count=1,pass_locations=None,failed_attempts=(),capture_batch=None):
        if row.shape[0]*row.shape[1]>180000:return
        try:
            sample=(png(Image.fromarray(row)),tuple(passes),dict(group=list(group),kind=kind,text=text,row_shape=list(row.shape),recorded_at=datetime.now(timezone.utc).isoformat(timespec='microseconds')))
            if capture_batch is not None:sample[2]['capture_batch']=capture_batch
            if row_count!=1:sample[2]['physical_rows']=row_count
            if pass_locations is not None and len(pass_locations)==len(sample[1]):
                sample[2]['pass_locations']=tuple(tuple(x) for x in pass_locations)
            if failed_attempts:
                sample[2]['failed_attempts']=[dict(physical_row=r,attempt=a,reason=reason) for r,a,reason in failed_attempts]
            with self.lock:
                if sweeper and kind=='line' and accepted_item is not None:
                    sample[2]['sample_class']='accepted_ocr_sweeper'
                    self.sweeper_items[accepted_item]=sample
                    self.sweeper_items.move_to_end(accepted_item)
                    if len(self.sweeper_items)>4:self.sweeper_items.popitem(last=False)
                elif sweeper and kind.startswith('uncertain'):
                    sample[2]['sample_class']='sweeper_review'
                    self.sweeper_reviews.append(sample)
                elif kind=='line' and accepted_item is not None:
                    # The caller supplies the parsed recipient/name/qty
                    # tuple only for accepted OCR item events.
                    sample[2]['sample_class']='accepted_ocr_item'
                    self.accepted_items[accepted_item]=sample
                    self.accepted_items.move_to_end(accepted_item)
                    if len(self.accepted_items)>8:self.accepted_items.popitem(last=False)
                elif kind=='line' and accepted_adena is not None:
                    sample[2]['sample_class']='accepted_ocr_adena'
                    self.accepted_adena[accepted_adena]=sample
                    self.accepted_adena.move_to_end(accepted_adena)
                    if len(self.accepted_adena)>4:self.accepted_adena.popitem(last=False)
                elif kind=='template_line' and accepted_adena is not None:
                    sample[2]['sample_class']='accepted_native_adena'
                    self.native_adena[accepted_adena]=sample
                    self.native_adena.move_to_end(accepted_adena)
                    if len(self.native_adena)>8:self.native_adena.popitem(last=False)
                else:
                    bucket=self.failures if kind.startswith('uncertain') or kind in ('xp_partial','sp_partial') else self.successes
                    bucket.append(sample)
        except Exception:pass
    def count(self):
        with self.lock:return len(self.failures)+len(self.sweeper_reviews),len(self.successes)+len(self.accepted_items)+len(self.accepted_adena)+len(self.native_adena)+len(self.sweeper_items)
    def export(self,path,metadata):
        # Preserve synchronous callers, including automatic session-end saves.
        self._atomic_export(path,lambda temp:self._export(temp,metadata))

    @staticmethod
    def _atomic_export(path,write):
        # Manual and automatic exports share the same atomic publish path.
        # An interrupted export must not destroy a previously saved ZIP.
        with performance.timed('evidence_export'):
            target=Path(path)
            fd,name=tempfile.mkstemp(prefix='.ocr-evidence-',suffix='.tmp',dir=target.parent)
            os.close(fd)
            temp=Path(name)
            try:
                write(temp)
                with zipfile.ZipFile(temp) as archive:
                    if archive.testzip() is not None:raise OSError('OCR evidence ZIP failed integrity check.')
                os.replace(temp,target)
            finally:
                temp.unlink(missing_ok=True)

    def prepare_export(self,metadata):
        """Capture detached metadata and retained immutable evidence before writing."""
        from copy import deepcopy
        entries,context=self.retained_entries()
        if not entries:raise ValueError('No OCR evidence yet. Enable collection, start a session and generate chat messages.')
        return deepcopy(metadata),entries,context

    @staticmethod
    def write_prepared(path,prepared):
        """Worker entry point; never accesses the live evidence collector."""
        metadata,entries,context=prepared
        def write(temp):
            with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as archive:
                OcrEvidence.write_entries(archive,metadata,entries,context)
        OcrEvidence._atomic_export(path,write)
        return Path(path),None

    def retained_entries(self,*,predicate=None,include_context=True):
        # Capture the bounded published entries under the lock, then
        # detach mutable metadata outside it. Immutable PNG and frame
        # bytes are shared by deepcopy, not re-encoded or duplicated.
        from copy import deepcopy
        with self.lock:
            entries=list(self.failures)+list(self.sweeper_reviews)+list(self.successes)+list(self.accepted_items.values())+list(self.sweeper_items.values())+list(self.accepted_adena.values())+list(self.native_adena.values())
            context=self.context if include_context else None
        # Published entries are not mutated by the collector. Filter before
        # detaching to avoid copying out-of-window metadata or the queued
        # frame context that recent snapshots deliberately never export.
        if predicate is not None:entries=[sample for sample in entries if predicate(sample)]
        return deepcopy(entries),deepcopy(context)

    def _export(self,path,metadata):
        entries,context=self.retained_entries()
        if not entries:raise ValueError('No OCR evidence yet. Enable collection, start a session and generate chat messages.')
        with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            self.write_entries(archive,metadata,entries,context)

    @staticmethod
    def write_entries(archive,metadata,entries,context=None):
        """Share the established OCR ZIP layout with windowed exports."""
        manifest=dict(version=VERSION,**metadata,samples=[],context=None)
        if context:
            data,size,info=context
            # Encoding the immutable snapshot outside the lock leaves
            # the capture producer free to publish a newer snapshot.
            archive.writestr('latest-queued-chat.png',png(Image.frombytes('RGB',size,data),compress_level=6),compress_type=zipfile.ZIP_STORED)
            manifest['context']=dict(info,note='Latest queued frame; may not correspond to individual review rows.')
        for i,(raw,passes,info) in enumerate(entries,1):
            prefix=f'row-{i:02d}'
            # PNG already contains compressed image data. Avoid a second
            # Deflate pass on the export/UI thread; JSON stays compressed.
            archive.writestr(prefix+'/raw.png',raw,compress_type=zipfile.ZIP_STORED)
            entry=dict(info,folder=prefix,passes=[])
            locations=entry.pop('pass_locations',None)
            if passes and all(len(p)==4 for p in passes):entry['ocr_pass_schema']=1
            for j,(data,result,nearest,*profile) in enumerate(passes,1):
                name=f'ocr-{j:02d}.png'
                archive.writestr(prefix+'/'+name,data,compress_type=zipfile.ZIP_STORED)
                item=dict(image=name,text=result,nearest=nearest)
                if profile:
                    if len(profile)!=1 or profile[0] not in OCR_PASS_PROFILES:
                        raise ValueError('Unsupported OCR evidence pass profile')
                    item['profile']=profile[0]
                if locations is not None:item.update(physical_row=locations[j-1][0],attempt=locations[j-1][1])
                entry['passes'].append(item)
            manifest['samples'].append(entry)
        archive.writestr('manifest.json',json.dumps(manifest,indent=2,ensure_ascii=False))

    def export_automatic(self,directory,metadata):
        """Publish a complete ZIP, never a partially written evidence file."""
        directory=Path(directory)
        directory.mkdir(parents=True,exist_ok=True)
        if not any(self.count()):return None
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        target=directory/f'l2-ocr-evidence-{stamp}-{uuid.uuid4().hex[:12]}.zip'
        self.export(target,metadata)
        return target
