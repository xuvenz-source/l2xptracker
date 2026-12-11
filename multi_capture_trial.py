"""Explicit multi-region research trial; no recognizers or live events."""
from collections import Counter
import time
import numpy as np
from window_capture import WindowCapture, FrameGeometry, region_slices
from window_capture_test import observation_state, DURATION, POLL_INTERVAL
from leveling import binding_for
from vitals import clean_vitals
from target_calibration import validate_calibration, matches_binding

LABELS = {'chat': 'Chat', 'player': 'Player frame', 'level': 'Level',
          'percent': 'XP %', 'target': 'Target frame'}
FIELDS = ('left', 'top', 'width', 'height')


def calibrated_regions(target, chat, status, saved):
    """Use exact binding and already calibrated client rectangles only."""
    binding = binding_for(target)
    regions = {'chat': dict(chat)}
    if isinstance(status, dict) and status.get('binding') == binding:
        vitals = clean_vitals(status.get('vitals'), target.width, target.height)
        if vitals is not None:
            regions['player'] = {k: vitals['frame'][k] for k in FIELDS}
        for name in ('level', 'percent'):
            rect = status.get('regions', {}).get(name)
            if rect is not None:
                regions[name] = {k: rect[k] for k in FIELDS}
    try:
        c = validate_calibration((saved or {}).get('target_calibration'))
        if c['enabled'] and matches_binding(c, {k: getattr(target, k) for k in
                                               ('title', 'window_class', 'width', 'height')}):
            regions['target'] = dict(c['frame'])
    except (ValueError, TypeError, AttributeError, KeyError):
        pass
    # Validate the entire explicit selection; never silently shrink it.
    region_slices(FrameGeometry(target.width, target.height, 0, 0,
                                target.width, target.height), regions)
    return regions


def multi_trial(api, target, regions, halt, publish, *, source_factory=WindowCapture,
                duration=DURATION, clock=time.monotonic, wait=None, chat_shadow=None, recover=False,
                region_preview=None):
    """Sample all requested regions from one batch; export only counters."""
    if not regions or 'chat' not in regions or any(n not in LABELS for n in regions):
        raise ValueError('Invalid trial regions')
    wait = halt.wait if wait is None else wait
    counts = {name: Counter() for name in regions}
    previous = {}
    sequence = 0
    generation = None
    shared = Counter()
    start = last_publish = clock()
    # Target UI can be absent. Chat and other calibrated regions remain strict.
    optional=('target',) if 'target' in regions else ()
    if recover:
        from capture_lifecycle import CaptureLifecycle
        source=CaptureLifecycle(api,target,regions,optional_regions=optional,
                                factory=source_factory,clock=clock)
    else:
        source=source_factory(api,target,regions,optional_regions=optional)
    epoch=0
    error = None
    shadow_failed=False
    try:
        if not recover:source.start()
        while not halt.is_set() and clock() - start < duration:
            before = {name: observation_state(api, target, rect)
                      for name, rect in regions.items()}
            if recover:
                delivery=source.poll()
                if source.terminal is not None:
                    error=source.terminal
                    break
                batch=delivery.batch
                if delivery.epoch!=epoch:
                    if epoch:shared['source_restarts']+=1
                    epoch=delivery.epoch
                    previous.clear();sequence=0;generation=None
                    if region_preview is not None:region_preview.reset_source()
                    if chat_shadow is not None and not shadow_failed:
                        try:chat_shadow.reset_source()
                        except Exception:shadow_failed=True
                if delivery.status not in ('frame','no_new_frame'):
                    previous.clear()
                    before={name:'unavailable' for name in regions}
            else:
                batch=source.read(after=sequence)
            if batch is not None:
                missing=batch.unavailable
                if (missing-set(('target',)) or missing.intersection(batch.crops)
                        or set(batch.crops)|missing != set(regions)):
                    error = 'capture_failed'
                    break
                shared['fresh_batches'] += 1
                if sequence:
                    shared['superseded'] += max(0, batch.sequence-sequence-1)
                if generation is not None and generation != batch.generation:
                    shared['continuity_changes'] += 1
                    previous.clear()
                generation = batch.generation
                sequence = batch.sequence
                for name, rect in regions.items():
                    after = observation_state(api, target, rect)
                    state = after if before[name] == after else 'uncertain'
                    count = counts[name]
                    if name=='chat' and chat_shadow is not None and not shadow_failed:
                        try:chat_shadow.observe(batch,clock(),state)
                        except Exception:shadow_failed=True
                    if region_preview is not None:
                        region_preview.observe(name,batch,state,
                            lambda:observation_state(api,target,rect))
                    if name in missing:
                        count['region_unavailable'] += 1
                        previous.pop(name,None)
                        continue
                    count[state+'_fresh'] += 1
                    pixels = batch.crops[name]
                    epoch=batch.region_epochs.get(name,0)
                    prior = previous.get(name)
                    if prior is not None and prior[2]!=epoch:
                        count['region_continuity_changes'] += 1
                        prior=None
                    if prior is not None:
                        if prior[0] != state:
                            count['context_changes'] += 1
                        elif state not in ('uncertain','unavailable') and not np.array_equal(pixels, prior[1]):
                            count[state+'_changed'] += 1
                    previous[name] = (state, pixels, epoch)
            else:
                if chat_shadow is not None and not shadow_failed:
                    try:chat_shadow.observe(None,clock(),before['chat'])
                    except Exception:shadow_failed=True
                for name, state in before.items():
                    if name in previous and state != previous[name][0]:
                        del previous[name]
            if not recover and source.buffer.closed:
                error = 'source_closed'
                break
            now = clock()
            if now-last_publish >= .25:
                publish(dict(counts['chat']), max(0., duration-(now-start)))
                last_publish = now
            wait(POLL_INTERVAL)
    except Exception:
        error = 'capture_failed'
    finally:
        try:
            if recover:source.close()
            else:source.stop()
        except Exception:
            error = 'stop_failed'
    result=dict(counts=dict(counts['chat']), region_counts={n: dict(c) for n,c in counts.items()},
                shared=dict(shared), source=source.report()['source'] if recover else source.buffer.report(), error=error,
                cancelled=halt.is_set())
    if recover:result['lifecycle']=source.report()['lifecycle']
    if chat_shadow is not None:
        result['chat_shadow']=dict(counts=chat_shadow.report(),failed=shadow_failed,
                                  scope='Read-only row overlap; no OCR or reward counts.')
        preview=chat_shadow.preview_report()
        if preview is not None:result['chat_shadow']['native_preview']=preview
    if region_preview is not None:result['region_preview']=region_preview.report()
    return result
