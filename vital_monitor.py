"""Independent, bounded passive sampling for live HP/MP widgets."""
import math,queue,threading,time
from collections import OrderedDict
from datetime import datetime,timezone
import numpy as np
from leveling import binding_for
from vital_digits import recognise_vital_pair,native_miss_evidence,neutral_vital_evidence,exact_native_pair,exact_pair_reader,luminance_mask_reader
from experimental_tahoma import vital_candidate,count,active as tahoma_active
from vital_pair_witness import provisional_hp_pair
from PIL import Image
from performance_stats import performance
from diagnostics import diagnostic
from vitals import crop_bar,bar_fraction,read_vital_pair,display_value,vital_signature,compatible_pair,fill_colour_evidence,endpoint_fraction_for_bar,FillTrackReader

CACHE_LIMIT=96
MISS_HISTORY_LIMIT=8  # distinct threshold-mask observations per bar
MISSING_FILL_HISTORY_LIMIT=4  # distinct full-track occupancy summaries per bar
FILL_CONTROL_BANDS=6  # five 20% bands below full, plus full
FILL_CONTROL_INTERVAL=5.  # at most one expensive control sample per bar per interval
FILL_CONTROL_REFRESH=240.  # revisit a band's success control at most every four minutes
MISS_OBSERVATION_REFRESH=60.  # refresh timestamps of exact repeated failures, not masks
FILL_CACHE_MAX_BYTES=32*1024  # per HP/MP bar; unusually large crops bypass caching
RETRY_SECONDS=.75
CHANGE_INTERVAL=.35
MAX_RETRY_SECONDS=6.
FILL_CONFLICT_RETRY_SECONDS=6.  # preserve first independent retry
FILL_CONFLICT_MAX_RETRY_SECONDS=24.  # repeated exact-input failures only
FAILURE_HISTORY_LIMIT=16  # per bar, exact OCR signature and fill
FAILURE_HISTORY_TTL=30.  # forget inactive failures after their retry window
SCHEDULER_COUNTS=('native_frames','unresolved_frames','missing_fill_frames',
                  'ocr_started','ocr_start_failed','ocr_verified','ocr_failed','ocr_stale',
                  'native_fill_conflict_backoff_ticks','endpoint_recovered_frames')
CAPTURE_COUNTS=('started','start_failed','accepted','unavailable','stale')
CAPTURE_UNAVAILABLE_REASONS=('minimised','covered','window_unavailable','not_focused',
                             'geometry_unavailable','size_changed','region_outside_client',
                             'region_outside_desktop','geometry_changed_during_capture',
                             'policy_changed','capture_error','other','unspecified')
CAPTURE_COST_CATEGORIES=frozenset(('accepted','stale',*(prefix+reason for prefix in ('preflight_','unavailable_') for reason in CAPTURE_UNAVAILABLE_REASONS)))
DISPLAY_SOURCES=('inactive','no_capture','stale_capture','missing_fill','native','native_endpoint','ocr_cache','provisional','fill_only')


def numeric_crop(rgb,region):
    """Own only the exact centre pixels consumed by every numeric decoder."""
    r=region
    # Keep the original vertical padding and use the actual clipped width,
    # not the requested region width, to preserve the original centre.
    bar=rgb[max(0,r['top']-1):r['top']+r['height']+1,r['left']:r['left']+r['width']]
    w=bar.shape[1]
    return bar[:,max(0,w//2-50):min(w,w//2+50)].copy()


def capture_vital_frame(target,region,gate,revision,focus_only):
    """Capture a current frame or a fixed diagnostic reason, never raw errors.

    Reject known unavailable clients before creating a screen context.
    On success repeat the full established capture check inside that
    context and retain the post-grab check and revision guard.
    """
    from window_focus import Windows,capture_client_region,capture_region,capture_interruption
    rgb=None;reason='capture_error';skipped=False
    try:
        with performance.timed('vital_capture'):
            api=Windows()
            local,blocked,focused=capture_client_region(api,target,region,pause_on_blur=focus_only)
            if local is None:
                reason=capture_interruption(blocked);skipped=True
            elif not focused and not api.region_clear(target.hwnd,local):
                # A covered background client can be rejected without
                # opening MSS. This is a veto only: a clear result never
                # authorizes capture or skips either full validation.
                reason='covered';skipped=True
            else:
                import mss
                with mss.mss() as screen:
                    rect,blocked=capture_region(api,target,region,screen.monitors[0],pause_on_blur=focus_only)
                    if rect is None:reason=capture_interruption(blocked)
                    else:
                        shot=screen.grab(rect)
                        after,blocked=capture_region(api,target,region,screen.monitors[0],pause_on_blur=focus_only)
                        if after==rect:
                            rgb=np.asarray(shot)[:,:,:3][:,:,::-1].copy()
                            reason=None
                        else:reason=capture_interruption(blocked)
            with gate.lock:
                if not gate.accepts_vital(revision):
                    rgb=None;reason='policy_changed'
    except Exception:
        rgb=None;reason='capture_error'
    return rgb,reason,skipped


class VitalMonitor:
    def __init__(self):
        self.frames=queue.Queue();self.numbers=queue.Queue()
        self.capture_busy=False;self.ocr_busy=set();self.key=None
        self.next_capture=0;self.sample=None;self.readings={};self.invalid_since=0
        self.desktop_source_epoch=0;self.desktop_suppressed=False;self.desktop_base_key=None
        self.native_suppressed_ticks=0;self.native_source_switches=0
        self.scheduler_counts={k:dict.fromkeys(SCHEDULER_COUNTS,0) for k in ('hp','mp')}
        self.capture_counts=dict.fromkeys(CAPTURE_COUNTS,0)
        self.capture_unavailable_reasons=dict.fromkeys(CAPTURE_UNAVAILABLE_REASONS,0)
        self.capture_preflight_skips=0
        self.capture_costs={}
        self.first_display_counts={k:dict.fromkeys(DISPLAY_SOURCES,0) for k in ('hp','mp')}
        self.last_first_display_capture=0
        self.first_displayed_captures=0
        self.clear_native_misses()
        self.clear_evidence()
    def invalidate_character_capture(self):
        callback=getattr(self,'character_invalidator',None)
        if callback is not None:
            try:callback()
            except Exception:pass
    def tick(self,a,config,generation,now,*,native_covered=False):
        layout=config.get('vitals');target=a.target
        gate=a.pause_gate
        revision,focus_only=gate.vital_policy()
        # Manual pause freezes farming statistics, not the live HP/MP feed.
        active=bool(layout and target and config['binding']==binding_for(target) and a.running and not a.selecting)
        base_key=(generation,revision,a.run_id,target.hwnd,target.pid) if active else None
        suppressed=bool(active and native_covered is True and not gate.snapshot()[0])
        if suppressed!=self.desktop_suppressed:
            self.desktop_source_epoch+=1;self.native_source_switches+=1
            self.desktop_suppressed=suppressed
        if suppressed:self.native_suppressed_ticks+=1
        key=None if suppressed else base_key
        if key is not None and self.desktop_source_epoch:key=(*key,self.desktop_source_epoch)
        base_changed=base_key!=self.desktop_base_key
        self.desktop_base_key=base_key
        collect=getattr(a,'ocr_evidence',None) is not None
        if not collect and (self.native_misses or self.miss_attempts or self.missing_fill or any(self.fill_controls.values())):self.clear_native_misses()
        if key!=self.key:
            self.invalidate_character_capture()
            if base_changed and base_key is not None:self.clear_native_misses()
            self.key=key;self.sample=None;self.next_capture=0;self.invalid_since=now
            self.clear_evidence()
        while True:
            try:token,stamp,rgb,*details=self.frames.get_nowait()
            except queue.Empty:break
            self.capture_busy=False
            if token!=key or key is None or stamp<self.invalid_since:
                self.capture_counts['stale']+=1
                self.record_capture_cost('stale',details)
                continue
            if rgb is None:
                self.invalidate_character_capture()
                self.capture_counts['unavailable']+=1
                reason=details[0] if details else 'unspecified'
                if reason not in self.capture_unavailable_reasons:reason='other'
                self.capture_unavailable_reasons[reason]+=1
                preflight=len(details)>1 and details[1] is True
                if preflight:self.capture_preflight_skips+=1
                self.record_capture_cost(('preflight_' if preflight else 'unavailable_')+reason,details)
                self.sample=None;self.invalid_since=stamp;self.clear_evidence();continue
            self.capture_counts['accepted']+=1
            self.record_capture_cost('accepted',details)
            observer=getattr(self,'character_observer',None)
            if observer is not None:
                try:observer(a,config,key,stamp,rgb,now)
                except Exception:pass # optional identity must not interrupt vitals
            with performance.timed('vital_decode'):
                bars={k:crop_bar(rgb,r) for k,r in layout['bars'].items()}
                fill_readers={k:FillTrackReader(b,k) for k,b in bars.items()}
                fractions={k:self.fraction_for(k,b,_reader=fill_readers[k]) for k,b in bars.items()}
                for k,fraction in fractions.items():
                    if fraction is None:self.scheduler_counts[k]['missing_fill_frames']+=1
                missing_bars={};numeric_identities={}
                if collect:
                    for k,b in bars.items():
                        if fractions[k] is None:
                            try:
                                numeric=numeric_crop(rgb,layout['bars'][k])
                                missing_bars[k]=numeric
                                raw=self.crop_identity(numeric)
                                numeric_identities[k]=raw
                                self.record_missing_fill(k,b,numeric_bar=numeric,now=now,_share_geometry=True,_reader=fill_readers[k],_raw=raw)
                            except Exception:pass # diagnostics cannot interrupt the HUD
                # Fill still uses the entire measured bar. Every numeric
                # decoder and signature consumes only the centre 100 columns,
                # including one extra row above/below the fill track.
                # The worker must not retain the unused full bar or frame.
                numeric_bars={k:numeric_crop(rgb,r) for k,r in layout['bars'].items() if fractions[k] is not None}
                self.sample=(stamp,fractions)
                self.latest={}
                # A missing production fill still may use exact native digit
                # geometry for the endpoint rescue below. Keep the one current
                # immutable geometry until that decision, not an old output.
                geometry_used=set(numeric_bars)
                for k in tuple(self.native_attempts):
                    if k not in numeric_bars:self.native_attempts.pop(k,None)
                # Native recognition runs on the newest pixels, even while an
                # older Tesseract fallback is still in flight. No process launch.
                self.native={};self.provisional={};self.provisional_sources={};self.native_fill_conflicts={};self.endpoint_recovery={}
                for k,bar in numeric_bars.items():
                    fraction=fractions[k]
                    raw=self.crop_identity(bar)
                    numeric_identities[k]=raw
                    # Native decoder thresholds differ from the OCR signature.
                    # Cache only the exact luminance crop and measured fraction;
                    # never reuse a different visible digit or fill measurement.
                    gray_shape,gray_bytes=self.gray_identity_for(k,bar,raw=raw)
                    identity=(bar.shape,gray_shape,gray_bytes,fraction,tahoma_active())
                    previous=self.native_attempts.get(k)
                    if previous is not None and previous[0]==identity:
                        native,provisional,fill_conflict,provisional_source=previous[1:]
                    else:
                        # Decode the same luminance bytes already used by the
                        # exact cache identity. Both paths share a read-only view.
                        gray,mask_for,exact_for=self.native_geometry_for(k,gray_shape,gray_bytes)
                        native=recognise_vital_pair(bar,fraction,gray=gray,_exact_for=exact_for)
                        provisional=vital_candidate(bar,fraction,gray=gray,_mask_for=mask_for) if tahoma_active() and native is None else None
                        provisional_source='generated' if provisional is not None else None
                        exact=exact_for() if native is None and provisional is None else None
                        fill_conflict=exact is not None and not compatible_pair(exact,fraction)
                        # Experimental provisional display only. Preserve the
                        # established native, generated and OCR cache priority;
                        # do not let this witness suppress independent OCR.
                        if k=='hp' and tahoma_active() and native is None and provisional is None and exact is None:
                            try:
                                provisional=provisional_hp_pair(k,mask_for,fraction)
                                if provisional is not None:
                                    provisional_source='observed_hp'
                                    count('vitals_observed_hp_provisional')
                            except Exception:
                                diagnostic('Observed HP witness comparison failed',exc_info=True)
                        self.native_attempts[k]=(identity,native,provisional,fill_conflict,provisional_source)
                    self.native_fill_conflicts[k]=fill_conflict
                    # Only unresolved native reads need the five-mask OCR
                    # signature. Native successes never consult OCR cache
                    # or schedule fallback work; None is not a cache key.
                    signature=None if native is not None else self.signature_for(k,bar,raw=raw)
                    self.latest[k]=(stamp,bar,fraction,signature)
                    if collect and native is None:
                        # Diagnostic identity includes actual RGB, not merely
                        # luminance. Neutral masks can change at equal gray.
                        # It is independent of the native decision cache so
                        # starting collection on a static frame works too.
                        fill_identity=self.fill_attempts.get(k)
                        diagnostic_identity=(raw,fraction,fill_identity[0] if fill_identity is not None else None)
                        if self.miss_attempts.get(k)!=diagnostic_identity:
                            try:
                                gray,mask_for,_=self.native_geometry_for(k,gray_shape,gray_bytes)
                                if self.record_native_miss(k,bar,gray,fraction,fill_bar=bars[k],now=now,_mask_for=mask_for,_reader=fill_readers[k]):
                                    self.miss_attempts[k]=diagnostic_identity
                            except Exception:
                                pass # diagnostics never interrupt vitals
                        elif fill_identity is not None:
                            try:self.refresh_miss_observation('native',k,self.native_misses.get(k),now)
                            except Exception:pass
                    if collect and native is not None:
                        try:
                            self.record_fill_control(k,bars[k],native,fraction,gray_shape,gray_bytes,now,_reader=fill_readers[k])
                        except Exception:pass # optional diagnostics must not interrupt vitals
                    self.native[k]=native
                    self.provisional[k]=provisional
                    if provisional_source is not None:self.provisional_sources[k]=provisional_source
                    self.scheduler_counts[k]['native_frames' if native is not None else 'unresolved_frames']+=1
                # Experimental second chance only. The original sample,
                # counters, miss evidence, and fallback input stay intact.
                # Never give the alternative fraction to OCR or generated tables.
                if tahoma_active():
                    for k,fill_bar in bars.items():
                        fraction=fractions[k]
                        if self.native.get(k) is not None or self.provisional.get(k) is not None:continue
                        if fraction is not None:
                            if not self.native_fill_conflicts.get(k,False):continue
                            latest=self.latest[k]
                            if self.cached(k,latest[3],fraction) is not None:continue
                        try:
                            candidate=self.endpoint_fraction_for(k,fill_bar,_reader=fill_readers[k])
                            if candidate is None or candidate==fraction:continue
                            bar=numeric_bars.get(k)
                            if bar is None:bar=missing_bars.get(k)
                            if bar is None:bar=numeric_crop(rgb,layout['bars'][k])
                            geometry_used.add(k)
                            recovered=self.endpoint_pair_for(k,bar,candidate,fraction,_raw=numeric_identities.get(k))
                            if recovered is not None:
                                self.endpoint_recovery[k]=(candidate,recovered)
                                self.scheduler_counts[k]['endpoint_recovered_frames']+=1
                        except Exception:
                            diagnostic('Experimental native endpoint recovery failed; preserving established reading',exc_info=True)
                for cache in (self.signature_attempts,self.native_geometry_attempts):
                    for k in tuple(cache):
                        if k not in geometry_used:cache.pop(k,None)
        while True:
            try:token,stamp,k,signature,seen_fraction,result=self.numbers.get_nowait()
            except queue.Empty:break
            self.ocr_busy.discard(k)
            if token==key and key is not None and stamp>=self.invalid_since:
                if compatible_pair(result,seen_fraction):
                    self.scheduler_counts[k]['ocr_verified']+=1
                    self.remember(k,signature,result)
                    self.clear_failure(k,(signature,seen_fraction))
                else:
                    # A completed older failure may delay that exact input
                    # if it returns, but cannot delay different current pixels.
                    self.scheduler_counts[k]['ocr_failed']+=1
                    self.record_failure(k,(signature,seen_fraction),now)
            else:self.scheduler_counts[k]['ocr_stale']+=1
        # Only the newest capture is scheduled. Old results may populate
        # the cache, but cannot overwrite different current pixels.
        self.scheduler_gates.clear()
        for k,(stamp,bar,fraction,signature) in self.latest.items():
            if key is None or now-stamp>1.5:
                self.scheduler_gates[k]='stale_capture';continue
            if k in self.ocr_busy:
                self.scheduler_gates[k]='worker_busy';continue
            identity=(signature,fraction)
            if self.native.get(k) is not None:
                self.scheduler_gates[k]='native_verified';continue
            if self.cached(k,signature,fraction) is not None:
                self.scheduler_gates[k]='cached_verified';continue
            if k in self.endpoint_recovery and tahoma_active():
                self.scheduler_gates[k]='native_endpoint_verified';continue
            failed=self.retry_state(k,identity,now)
            # A conflicting OCR signature stays quarantined until normal
            # cache eviction or capture/session invalidation. Retrying that
            # exact input cannot improve a permanently rejected cache entry.
            if self.conflicted(k,signature):
                self.scheduler_gates[k]='signature_conflict';continue
            if failed is not None and self.native_fill_conflicts.get(k,False):
                # Keep the first independent OCR attempt and the original
                # six-second first retry. Progressively defer repeated
                # failures for this exact signature/fill, not changed
                # digits or changed fill. Never disable eventual retry.
                ordinary_delay=min(MAX_RETRY_SECONDS,RETRY_SECONDS*2**(failed[0]-1))
                extended_delay=min(FILL_CONFLICT_MAX_RETRY_SECONDS,
                                   FILL_CONFLICT_RETRY_SECONDS*2**(failed[0]-1))
                if now<failed[1]-ordinary_delay+extended_delay:
                    self.scheduler_counts[k]['native_fill_conflict_backoff_ticks']+=1
                    self.scheduler_gates[k]='native_fill_conflict_backoff';continue
            if failed is not None and now<failed[1]:
                self.scheduler_gates[k]='failure_backoff';continue
            previous,last=self.attempts.get(k,(None,-1e9))
            if now-last<(RETRY_SECONDS if identity==previous else CHANGE_INTERVAL):
                self.scheduler_gates[k]='rate_limit';continue
            self.ocr_busy.add(k);self.attempts[k]=(identity,now)
            short_circuit=tahoma_active()
            def read(token=key,stamp=stamp,k=k,bar=bar,fraction=fraction,signature=signature,short_circuit=short_circuit):
                result=None
                try:
                    with performance.timed('vital_ocr'):
                        if short_circuit:result=read_vital_pair(bar,fraction,signature=signature,short_circuit=True)
                        else:result=read_vital_pair(bar,fraction,signature=signature)
                except Exception:pass
                finally:self.numbers.put((token,stamp,k,signature,fraction,result))
            try:
                threading.Thread(target=read,daemon=True).start()
                self.scheduler_counts[k]['ocr_started']+=1
                self.scheduler_gates[k]='submitted'
            except Exception:
                self.ocr_busy.discard(k)
                self.scheduler_counts[k]['ocr_start_failed']+=1
                self.scheduler_gates[k]='start_failed'
                diagnostic('Vital OCR worker startup failed',exc_info=True)
        if active and not suppressed and not self.capture_busy and now>=self.next_capture:
            self.capture_busy=True;self.next_capture=now+.25
            region=dict(layout['frame'])
            def capture(token=key,stamp=now,target=target,region=region,revision=revision,focus_only=focus_only):
                rgb=None;reason='capture_error';skipped=False
                started=time.perf_counter();cpu_started=time.thread_time()
                try:rgb,reason,skipped=capture_vital_frame(target,region,gate,revision,focus_only)
                except Exception:pass
                finally:
                    elapsed=time.perf_counter()-started;cpu=time.thread_time()-cpu_started
                    self.frames.put((token,stamp,rgb,reason,skipped,elapsed,cpu))
            try:
                threading.Thread(target=capture,daemon=True).start()
                self.capture_counts['started']+=1
            except Exception:
                self.capture_busy=False
                self.capture_counts['start_failed']+=1
                diagnostic('Vital capture worker startup failed',exc_info=True)
        values={};self.readings={}
        capture_index=self.capture_counts['accepted']
        first_display=bool(active and self.sample and now-self.sample[0]<=1.5 and
                           capture_index!=self.last_first_display_capture)
        for k in ('hp','mp'):
            fraction=self.sample[1].get(k) if active and self.sample and now-self.sample[0]<=1.5 else None
            latest=self.latest.get(k)
            native=self.native.get(k) if latest is not None and fraction is not None else None
            pair=(native or self.cached(k,latest[3],fraction)) if latest is not None and fraction is not None else None
            rescue=self.endpoint_recovery.get(k) if active and self.sample and now-self.sample[0]<=1.5 and tahoma_active() else None
            endpoint_displayed=rescue is not None and pair is None
            if endpoint_displayed:
                fraction,native=rescue
                pair=native
            candidate=self.provisional.get(k) if fraction is not None and tahoma_active() and latest is not None and not self.conflicted(k,latest[3]) else None
            if pair is not None and candidate is not None:
                # OCR/native result always wins; candidate is never cached.
                observed=self.provisional_sources.get(k)=='observed_hp'
                comparison=(latest[3],'observed_hp',candidate) if observed and latest is not None else latest[3] if latest is not None else None
                if latest is not None and self.compared.get(k)!=comparison:
                    prefix='vitals_observed_hp_' if observed else 'vitals_'
                    count(prefix+('agree' if pair==candidate else 'disagree'));self.compared[k]=comparison
            self.readings[k]=(fraction,pair)
            text=display_value(fraction,pair)
            source=('inactive' if not active else 'no_capture' if self.sample is None else
                    'stale_capture' if now-self.sample[0]>1.5 else 'missing_fill' if fraction is None else
                    'native_endpoint' if endpoint_displayed else 'native' if native is not None else 'ocr_cache' if pair is not None else 'fill_only')
            if pair is None and candidate is not None and compatible_pair(candidate,fraction):
                text=f'~{candidate[0]}/{candidate[1]} - ~{round(fraction*100)}%'
                source='provisional'
            self.display_sources[k]=source
            if first_display and k in layout['bars']:
                self.first_display_counts[k][source]+=1
            values[k]=(k.upper(),text)
        if first_display:
            self.last_first_display_capture=capture_index
            self.first_displayed_captures+=1
        return values

    def clear_native_misses(self):
        self.native_misses={}
        self.miss_history={k:OrderedDict() for k in ('hp','mp')}
        self.miss_attempts={}
        self.missing_fill={}
        self.missing_fill_history={k:OrderedDict() for k in ('hp','mp')}
        self.missing_fill_attempts={}
        self.miss_observation_due={}
        self.fill_controls={k:{} for k in ('hp','mp')}
        self.fill_control_due={}
        self.fill_control_recorded={k:{} for k in ('hp','mp')}

    def record_fill_control(self,k,bar,pair,fraction,gray_shape,gray_bytes,now,*,_reader=None):
        """Sample production-native successes, stratified by fill band.

        First usable sample in each band, refreshed at bounded intervals;
        no raw RGB or name capture. Keep the last successful sample if a
        refresh is unavailable.
        These are production-compatible controls, not independent truth.
        Limit expensive mask generation even when a band is unavailable.
        """
        if k not in self.fill_controls or not compatible_pair(pair,fraction):return
        band=min(FILL_CONTROL_BANDS-1,int(fraction*5))
        controls=self.fill_controls[k]
        recorded=self.fill_control_recorded[k]
        if band in controls and now-recorded.get(band,now)<FILL_CONTROL_REFRESH:return
        if now<self.fill_control_due.get(k,0):return
        self.fill_control_due[k]=now+FILL_CONTROL_INTERVAL
        fill=fill_colour_evidence(bar,k,include_dark_control=True,_reader=_reader)
        if fill is None or fill['profiles'][0]['candidate_fraction']!=fraction:return
        gray,mask_for,_=self.native_geometry_for(k,gray_shape,gray_bytes)
        numeric=native_miss_evidence(gray,fraction,_mask_for=mask_for)
        if numeric is None or any(t['decoded_pair']!=list(pair) for t in numeric['thresholds']):return
        controls[band]=dict(recorded_at=datetime.now(timezone.utc).isoformat(),band=band,pair=list(pair),fraction=fraction,
                            numeric_comparison=numeric,fill_colour_comparison=fill)
        recorded[band]=now

    def refresh_miss_observation(self,category,k,report,now):
        """Record a real exact repeat without recreating its existing masks.

        The caller has already matched the current captured RGB identity
        (and fill, where applicable). A repeat is not new glyph evidence.
        """
        if report is None or now is None:return
        key=(category,k)
        if now<self.miss_observation_due.get(key,0):return
        report['last_observed_at']=datetime.now(timezone.utc).isoformat()
        self.miss_observation_due[key]=now+MISS_OBSERVATION_REFRESH

    def record_missing_fill(self,k,bar,*,numeric_bar=None,now=None,_share_geometry=False,_reader=None,_raw=None):
        """Recent distinct bounded colour summaries when production fill abstains."""
        entry=self.fill_attempts.get(k)
        if entry is None:return # unbounded crops are not retained
        identity,fraction=entry
        if fraction is not None:return
        # The padded digit crop can change outside the unpadded fill track.
        # Keep its exact identity local and never export RGB bytes.
        raw=(self.crop_identity(numeric_bar) if _raw is None else _raw) if numeric_bar is not None else None
        attempt=(identity,raw)
        if self.missing_fill_attempts.get(k)==attempt:
            self.refresh_miss_observation('missing',k,self.missing_fill.get(k),now)
            return
        report=fill_colour_evidence(bar,k,_reader=_reader)
        if report is not None:
            numeric=None
            if numeric_bar is not None and numeric_bar.size:
                if _share_geometry:
                    # Only the tick's owned centre crop can share the current
                    # immutable luminance geometry with native endpoint rescue.
                    shape,data=self.gray_identity_for(k,numeric_bar,raw=raw)
                    gray,mask_for,_=self.native_geometry_for(k,shape,data)
                    numeric=native_miss_evidence(gray,None,_mask_for=mask_for)
                else:
                    gray=np.asarray(Image.fromarray(numeric_bar).convert('L'))
                    numeric=native_miss_evidence(gray,None)
                if numeric is not None:report['numeric_comparison']=numeric
            # Keep distinct spatial colour masks rather than raw RGB identities.
            # Identical mask evidence is one entry even if unrelated
            # pixels changed. Preserve the latest-first replacement policy.
            fingerprint=(report['height'],report['width'],tuple(
                p['packed_hex'] for p in report['profiles']),
                tuple(p['packed_hex'] for p in report.get('dark_colour_comparison',{}).get('profiles',())),
                None if numeric is None else (numeric['height'],numeric['width'],
                    tuple(t['packed_hex'] for t in numeric['thresholds'])))
            history=self.missing_fill_history[k]
            previous=history.get(fingerprint)
            if previous is not None:
                # Non-foreground RGB changes do not make a distinct mask.
                # Keep its original capture timestamp and refresh only
                # when an actual timed observation is supplied.
                report=previous
                self.refresh_miss_observation('missing',k,report,now)
            else:
                report['recorded_at']=datetime.now(timezone.utc).isoformat()
            history[fingerprint]=report;history.move_to_end(fingerprint)
            while len(history)>MISSING_FILL_HISTORY_LIMIT:history.popitem(last=False)
            self.missing_fill[k]=report
            self.missing_fill_attempts[k]=attempt
            if now is not None and previous is None:self.miss_observation_due['missing',k]=now+MISS_OBSERVATION_REFRESH

    def record_native_miss(self,k,bar,gray,fraction,*,fill_bar=None,now=None,_mask_for=None,_reader=None):
        """Retain a small set of distinct masks, never raw RGB in the report."""
        mask_for=luminance_mask_reader(gray) if _mask_for is None else _mask_for
        evidence=native_miss_evidence(gray,fraction,_mask_for=mask_for)
        if evidence is None:return
        neutral=neutral_vital_evidence(bar,gray,fraction,_mask_for=mask_for)
        evidence['neutral_comparison']=neutral
        fill=fill_colour_evidence(fill_bar,k,_reader=_reader) if fill_bar is not None else None
        if fill is not None:evidence['fill_colour_comparison']=fill
        identity=(evidence['height'],evidence['width'],evidence['fill_fraction'],
                  tuple(t['packed_hex'] for t in evidence['thresholds']),
                  tuple(t['packed_hex'] for t in neutral.get('thresholds',())),
                  (fill['height'],fill['width'],tuple(p['packed_hex'] for p in fill['profiles'])) if fill is not None else None)
        history=self.miss_history[k]
        previous=history.get(identity)
        if previous is not None:
            # Changed RGB does not imply new threshold evidence. Keep the
            # first observation and rate-limit timestamp updates on repeats.
            evidence=previous
            self.refresh_miss_observation('native',k,evidence,now)
        else:
            evidence['recorded_at']=datetime.now(timezone.utc).isoformat()
            if now is not None:self.miss_observation_due['native',k]=now+MISS_OBSERVATION_REFRESH
        history[identity]=evidence
        history.move_to_end(identity)
        while len(history)>MISS_HISTORY_LIMIT:history.popitem(last=False)
        self.native_misses[k]=evidence
        return True

    def native_observation_history(self,*,predicate=None):
        """Detach selected bounded history, without copying latest aliases.

        Called on the UI thread, which also records these observations.
        Filter before copying so recent snapshots do not detach old masks.
        """
        from copy import deepcopy
        sources=(
            ('history',self.miss_history,lambda values:values.values()),
            ('missing_fill_history',self.missing_fill_history,lambda values:values.values()),
            ('success_controls',self.fill_controls,lambda values:(values[b] for b in sorted(values))),
        )
        result={}
        for name,source,rows_for in sources:
            bars={}
            for kind,values in source.items():
                rows=[row for row in rows_for(values) if predicate is None or predicate(row)]
                if rows:bars[kind]=deepcopy(rows)
            result[name]=bars
        return result

    def native_miss_report(self):
        """Detached, bounded native-mask evidence from current/last collection."""
        from copy import deepcopy
        return dict(scope='Recent distinct native recognition misses during opted-in OCR evidence collection. Exact repeated failures may refresh last_observed_at without adding another mask observation. OCR fallback may subsequently succeed. Exact threshold and full-track colour masks, with aggregate occupancy; not screenshots. Most recent sample also available in bars; missing_fill retains the latest fill abstention per bar and missing_fill_history retains distinct recent occupancy summaries with optional exact centre threshold comparisons, never verified without fill.',
                    capacity_per_bar=MISS_HISTORY_LIMIT,bars=deepcopy(self.native_misses),
                    missing_fill=deepcopy(self.missing_fill),
                    missing_fill_capacity_per_bar=MISSING_FILL_HISTORY_LIMIT,
                    success_controls_scope='Most recent retained production-native compatible sample per fill band, refreshed no more than every four minutes per band; not independent ground truth. Diagnostic only.',
                    success_controls_capacity_per_bar=FILL_CONTROL_BANDS,
                    **self.native_observation_history())

    @staticmethod
    def fill_identity(bar,reader=None):
        if reader is not None and reader.bar is bar:return reader.identity()
        return (bar.shape,bar.dtype.str,bar.tobytes())

    def fraction_for(self,k,bar,*,_reader=None):
        """Skip repeated fill decoding only for byte-identical full bar crops."""
        if bar.nbytes>FILL_CACHE_MAX_BYTES:
            self.fill_attempts.pop(k,None)
            return bar_fraction(bar,k,_reader=_reader)
        identity=self.fill_identity(bar,_reader)
        previous=self.fill_attempts.get(k)
        if previous is not None and previous[0]==identity:return previous[1]
        fraction=bar_fraction(bar,k,_reader=_reader)
        self.fill_attempts[k]=(identity,fraction)
        return fraction

    def endpoint_fraction_for(self,k,bar,*,_reader=None):
        """Use this crop's exact identity, never assume a preceding fill call."""
        if bar.nbytes>FILL_CACHE_MAX_BYTES:
            self.endpoint_attempts.pop(k,None)
            return endpoint_fraction_for_bar(bar,k,_reader=_reader)
        identity=self.fill_identity(bar,_reader)
        prior=self.endpoint_attempts.get(k)
        if prior is not None and prior[0]==identity:return prior[1]
        fraction=endpoint_fraction_for_bar(bar,k,_reader=_reader)
        # Reuse the retained production key object where it matches.
        entry=self.fill_attempts.get(k)
        if entry is not None and entry[0]==identity:identity=entry[0]
        self.endpoint_attempts[k]=(identity,fraction)
        return fraction

    def endpoint_pair_for(self,k,bar,candidate,production,*,_raw=None):
        """Exact native tables only; no generated glyph or OCR votes."""
        if candidate is None:return None
        shape,data=self.gray_identity_for(k,bar,raw=_raw)
        gray,_,exact_for=self.native_geometry_for(k,shape,data)
        pair=recognise_vital_pair(bar,candidate,gray=gray,_exact_for=exact_for)
        if not compatible_pair(pair,candidate) or compatible_pair(pair,production):return None
        return pair

    @staticmethod
    def crop_identity(bar):
        width=bar.shape[1]
        crop=bar[:,max(0,width//2-50):min(width,width//2+50)]
        return (crop.shape,crop.dtype.str,crop.tobytes())

    def crop_state(self,k,bar,raw=None):
        """One exact raw centre identity per bar, lazily populated."""
        identity=self.crop_identity(bar) if raw is None else raw
        prior=self.signature_attempts.get(k)
        if prior is not None and prior[0]==identity:return prior
        state=(identity,None,None)
        self.signature_attempts[k]=state
        return state

    def signature_for(self,k,bar,*,raw=None):
        """Build the exact OCR identity only when fallback is needed."""
        identity,signature,gray=self.crop_state(k,bar,raw)
        if signature is None:
            signature=vital_signature(bar)
            self.signature_attempts[k]=(identity,signature,gray)
        return signature

    def gray_identity_for(self,k,bar,*,raw=None):
        """Share the exact centre identity without computing OCR masks."""
        identity,signature,gray=self.crop_state(k,bar,raw)
        if gray is None:
            width=bar.shape[1]
            crop=bar[:,max(0,width//2-50):min(width,width//2+50)]
            image=np.asarray(Image.fromarray(crop).convert('L'))
            gray=(image.shape,image.tobytes())
            self.signature_attempts[k]=(identity,signature,gray)
        return gray

    def native_geometry_for(self,k,shape,data):
        """One exact current luminance crop per bar, independent of fill.

        Different fill measurements must be verified again, but the exact
        geometry cannot change while the immutable luminance bytes agree.
        No generated-table decisions or OCR votes are retained here.
        """
        identity=(shape,data)
        prior=self.native_geometry_attempts.get(k)
        if prior is None or prior[0]!=identity:
            gray=np.frombuffer(data,dtype=np.uint8).reshape(shape)
            mask_for=luminance_mask_reader(gray)
            exact_for=exact_pair_reader(gray,_mask_for=mask_for)
            prior=(identity,gray,mask_for,exact_for)
            self.native_geometry_attempts[k]=prior
        return prior[1:]

    def record_capture_cost(self,category,details):
        """Aggregate worker duration at queue drain; no retained samples.

        Category is chosen by the same fixed-label lifecycle classifier as
        capture counters. Older queue records have no duration; exclude
        them rather than treating them as zero-cost work.
        """
        if category not in CAPTURE_COST_CATEGORIES or len(details)<4:return
        wall,cpu=details[2:4]
        if any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in (wall,cpu)):return
        row=self.capture_costs.setdefault(category,dict(samples=0,wall=0.,cpu=0.,max_wall=0.))
        row['samples']+=1;row['wall']+=wall;row['cpu']+=cpu
        row['max_wall']=max(row['max_wall'],wall)

    def capture_cost_report(self):
        return dict(scope='Completed worker duration classified when its result is drained. Excludes worker creation, queue wait, UI decode and OCR. Includes overlapping vital_capture timer; do not add them. Missing or invalid timings excluded. Stale results are counted separately. Categories distinguish preflight rejections from other unavailable captures.',
                    categories={k:dict(samples=v['samples'],total_wall_ms=round(v['wall']*1000,3),
                                       total_thread_cpu_ms=round(v['cpu']*1000,3),
                                       mean_wall_ms=round(v['wall']*1000/v['samples'],3),
                                       mean_thread_cpu_ms=round(v['cpu']*1000/v['samples'],3),
                                       max_wall_ms=round(v['max_wall']*1000,3))
                                for k,v in self.capture_costs.items()})

    def scheduler_report(self):
        """UI-thread snapshot of fixed-size lifetime counters, no pixels."""
        return dict(scope='Lifetime per-monitor capture and fallback lifecycle counts. '
                          'Each accepted frame contributes one native/unresolved/missing-fill count per configured bar. '
                          'OCR results count at queue drain; verified means compatible with the job fill, not necessarily displayed. '
                          'Latest gates describe scheduling order; display sources describe the actual last tick. '
                          'First display counts classify the first returned reading of each fresh accepted capture; superseded frames and later OCR updates are not counted again. These are monitor outputs, not proof of HUD visibility. '
                          'Endpoint recovered frames count compatible native rescue candidates (not necessarily displayed), a subset of original unresolved/missing-fill frames. '
                          'Native fill conflict backoff ticks count scheduler evaluations, not avoided OCR calls. '
                          'Capture counts classify drained frame results, which may have been submitted before the current session. Stale results are discarded. '
                          'Unavailable reasons are fixed labels for current-generation failures only; preflight skips count those rejected before opening the screen context.',
                    bars={k:dict(v) for k,v in self.scheduler_counts.items()},
                    latest_gates=dict(self.scheduler_gates),
                    latest_display_sources=dict(self.display_sources),
                    first_displayed_captures=self.first_displayed_captures,
                    first_display_sources={k:dict(v) for k,v in self.first_display_counts.items()},
                    latest_native_fill_conflicts=dict(self.native_fill_conflicts),
                    latest_provisional_sources=dict(self.provisional_sources),
                    latest_endpoint_recovered=sorted(self.endpoint_recovery),
                    capture=dict(self.capture_counts),capture_in_flight=self.capture_busy,
                    capture_unavailable_reasons=dict(self.capture_unavailable_reasons),
                    capture_preflight_skips=self.capture_preflight_skips,
                    native_desktop_suppression=dict(active=self.desktop_suppressed,
                        ticks=self.native_suppressed_ticks,source_switches=self.native_source_switches,
                        scope='UI scheduling ticks, not measured avoided capture calls.'),
                    capture_worker_cost=self.capture_cost_report(),
                    workers_in_flight=sorted(self.ocr_busy))

    def clear_evidence(self):
        self.scheduler_gates={};self.display_sources={}
        self.cache={k:OrderedDict() for k in ('hp','mp')}
        self.attempts={};self.failed_reads={};self.latest={};self.native={};self.provisional={};self.provisional_sources={};self.compared={};self.native_attempts={};self.native_geometry_attempts={};self.signature_attempts={};self.fill_attempts={};self.native_fill_conflicts={};self.endpoint_attempts={};self.endpoint_recovery={}

    def retry_state(self,k,identity,now):
        history=self.failed_reads.get(k)
        if history is None:return None
        # Expire from last retry deadline, even when no new failure arrives.
        for key,(_,deadline) in tuple(history.items()):
            if now>=deadline+FAILURE_HISTORY_TTL:history.pop(key)
        if not history:
            self.failed_reads.pop(k,None)
            return None
        return history.get(identity)

    def record_failure(self,k,identity,now):
        previous=self.retry_state(k,identity,now)
        failures=min(4,previous[0]+1) if previous is not None else 1
        delay=min(MAX_RETRY_SECONDS,RETRY_SECONDS*2**(failures-1))
        history=self.failed_reads.setdefault(k,OrderedDict())
        history[identity]=(failures,now+delay)
        history.move_to_end(identity)
        while len(history)>FAILURE_HISTORY_LIMIT:history.popitem(last=False)

    def clear_failure(self,k,identity):
        history=self.failed_reads.get(k)
        if history is None:return
        history.pop(identity,None)
        if not history:self.failed_reads.pop(k,None)

    def remember(self,k,signature,pair):
        cache=self.cache[k]
        if signature in cache and cache[signature]!=pair:
            cache[signature]=None
        else:cache[signature]=pair
        cache.move_to_end(signature)
        while len(cache)>CACHE_LIMIT:cache.popitem(last=False)

    def conflicted(self,k,signature):
        cache=self.cache[k]
        return signature in cache and cache[signature] is None

    def cached(self,k,signature,fraction):
        cache=self.cache[k];pair=cache.get(signature)
        if not compatible_pair(pair,fraction):return None
        cache.move_to_end(signature)
        return pair
