"""Opt-in prerelease Tahoma candidates, generated locally, never shipped as fonts.

Calibration run 46169022054, strongest per-profile digit candidate.
Fixed status uses the tied unscaled 11px model to avoid unnecessary filtering.
Generated candidates are provisional for vitals, comparison-only for rewards.
"""
import sys,threading
from collections import Counter
from functools import lru_cache
from types import MappingProxyType
import numpy as np
from PIL import Image
from version import BUILD_CHANNEL,VERSION
from preferences import read_bool,write_preference
from diagnostics import diagnostic
from font_library import mask_string,verified_profiles
from gdi_tahoma import GdiTahoma

ENABLED=BUILD_CHANNEL=='experimental'
# source pixels, target pixels, GDI quality, filter, phase, threshold
PROFILES={
 'Fixed status':(11,11,3,'Nearest',(0.,0.),80),
 'Level badge':(16,10,3,'Bilinear',(0.,.5),80),
 'Large':(32,17,0,'Box',(.5,0.),210),
 'Medium':(32,13,3,'Box',(.5,0.),140),
 'Small':(16,12,3,'Bilinear',(.5,.5),112),
}
FILTERS={'Nearest':Image.Resampling.NEAREST,'Bilinear':Image.Resampling.BILINEAR,'Box':Image.Resampling.BOX}
_lock=threading.Lock()
_counts=Counter()
_active=True

def initialise():
    global _active
    _active=read_bool('experimental_tahoma_enabled',True)

def active():return ENABLED and _active

def set_active(value):
    global _active
    if type(value) is not bool:raise ValueError('Expected boolean')
    write_preference('experimental_tahoma_enabled',value)
    _active=value

@lru_cache(maxsize=1)
def _static_corpus_report():
    """The shipped glyph corpus is fixed for this process.

    Cache only coverage aggregates, not images, dynamic counters, or
    generated candidates. No caller receives the mutable cached object.
    """
    from chat_glyphs import inventory_summary,normalized_ambiguity_summary
    from paired_glyphs import geometry_coverage_summary
    return dict(shared_glyph_inventory=inventory_summary(),
                normalized_glyph_ambiguity=normalized_ambiguity_summary(),
                paired_glyph_geometry=geometry_coverage_summary())


def report():
    from copy import deepcopy
    from chat_glyphs import _decode_packed
    from paired_glyphs import _paired_packed
    from expanded_reward_shadow import cache_summary as expanded_cache_summary
    cache=_decode_packed.cache_info()
    paired=_paired_packed.cache_info()
    from native_shadow_summary import summarize
    counts=counters()
    return dict(native_composition_summary=summarize(counts),expanded_reward_shadow_cache=expanded_cache_summary(),**deepcopy(_static_corpus_report()),paired_glyph_cache=dict(hits=paired.hits,misses=paired.misses,entries=paired.currsize,capacity=paired.maxsize),shared_glyph_cache=dict(hits=cache.hits,misses=cache.misses,entries=cache.currsize,capacity=cache.maxsize),schema=1,version=VERSION,channel=BUILD_CHANNEL,active=active(),profiles=PROFILES,counts=counts,scope='Current process only; counts are observations, not unique game events or measured accuracy.',glyph_coverage={p:coverage(p,candidates(p),known_shapes(p)) for p in PROFILES})

def count(label):
    # Snapshot the milestone under the lock, but never make recognition
    # workers wait for diagnostic disk I/O or log rotation.
    snapshot=None
    with _lock:
        _counts[label]+=1
        total=sum(_counts.values())
        if total%100==0:snapshot=dict(_counts)
    if snapshot is not None:diagnostic('Experimental Tahoma aggregate counters: %s',snapshot)

def count_many(labels):
    """Commit one complete observation; log outside the lock."""
    labels=tuple(labels)
    if not labels:return
    snapshot=None
    with _lock:
        before=sum(_counts.values())
        _counts.update(labels)
        if before//100!=(before+len(labels))//100:snapshot=dict(_counts)
    if snapshot is not None:diagnostic('Experimental Tahoma aggregate counters: %s',snapshot)

def counters():
    with _lock:return dict(_counts)

def sample(raster,source,target,method,phase):
    ratio=source/target
    a=np.pad(np.asarray(raster,dtype=np.uint8),4)
    w,h=a.shape[1],a.shape[0]
    ow=max(1,int((w-ratio)/ratio));oh=max(1,int((h-ratio)/ratio))
    x,y=(p*ratio for p in phase)
    return np.asarray(Image.fromarray(a).resize((ow,oh),FILTERS[method],box=(x,y,x+ow*ratio,y+oh*ratio)))

@lru_cache(maxsize=5)
def candidates(profile):
    if not ENABLED or sys.platform!='win32':return {}
    source,target,quality,method,phase,threshold=PROFILES[profile]
    try:
        masks={}
        with GdiTahoma(source,400,quality) as font:
            for digit in '0123456789':
                a=sample(font.render(digit),source,target,method,phase)>=threshold
                ys,xs=np.nonzero(a)
                if len(xs):
                    masks[digit]=mask_string(a[ys.min():ys.max()+1,xs.min():xs.max()+1])
        diagnostic('Experimental Tahoma profile %s: %s, %d candidate digits',profile,PROFILES[profile],len(masks))
        return masks
    except Exception:
        diagnostic('Experimental Tahoma profile unavailable: %s',profile,exc_info=True)
        return {}

def extend_lookup(verified,generated):
    """Only unique, nonconflicting generated shapes can extend the library."""
    groups={}
    for char,sig in generated.items():groups.setdefault(sig,set()).add(char)
    result=dict(verified)
    for sig,labels in groups.items():
        if len(labels)==1 and sig not in result:result[sig]=next(iter(labels))
    return result

def coverage(profile,generated,reference):
    """Shape evidence only; not a gameplay accuracy estimate."""
    known={c:{mask_string(v) for v in variants} for c,variants in reference.items()}
    out={}
    for char in '0123456789':
        sig=generated.get(char);variants=known.get(char,set())
        conflicts=sorted(c for c,shapes in known.items() if c!=char and sig in shapes)
        duplicates=sorted(c for c,shape in generated.items() if c!=char and shape==sig)
        status=('missing_candidate' if sig is None else 'conflict' if conflicts or duplicates else
                'unvalidated' if not variants else 'exact' if sig in variants else 'different')
        out[char]=dict(status=status,verified_variants=len(variants),conflicts=conflicts,duplicates=duplicates)
    return dict(profile=profile,digits=out,summary=dict(Counter(v['status'] for v in out.values())))

@lru_cache(maxsize=1)
def reference_inventory():
    return verified_profiles()

@lru_cache(maxsize=5)
def known_shapes(profile):
    return reference_inventory()[profile if profile in ('Fixed status','Level badge') else profile+' chat']

def safe_candidates(profile):
    generated=candidates(profile)
    reference=known_shapes(profile)
    # A cached reference inventory is fixed for this process. Keep the
    # generated content in the key so a different glyph set cannot reuse it.
    signatures=cached_reference_signatures(profile) if reference is reference_inventory()[profile if profile in ('Fixed status','Level badge') else profile+' chat'] else tuple((c,tuple(mask_string(v) for v in vs)) for c,vs in reference.items())
    return dict(_safe_candidates(profile,tuple(sorted(generated.items())),id(reference),signatures))

@lru_cache(maxsize=16)
def _safe_candidates(profile,generated,reference_id,reference_signatures):
    known={c:set(vs) for c,vs in reference_signatures}
    labels=Counter(sig for _,sig in generated)
    return tuple((c,sig) for c,sig in generated if labels[sig]==1 and not any(other!=c and sig in shapes for other,shapes in known.items()))

@lru_cache(maxsize=5)
def cached_reference_signatures(profile):
    return tuple((c,tuple(mask_string(v) for v in vs)) for c,vs in known_shapes(profile).items())

@lru_cache(maxsize=8)
def _vital_tables(verified,generated):
    """Cache immutable tables by their complete contents, not by object ID."""
    return MappingProxyType({
        threshold:MappingProxyType(extend_lookup(dict(lookup),dict(generated)))
        for threshold,lookup in verified
    })

def vital_candidate(bar,fraction,*,gray=None,_mask_for=None):
    if not active():return None
    from vital_digits import recognise_vital_pair,LOOKUP
    try:
        generated=safe_candidates('Fixed status')
        # Empty or rejected candidate sets must not suppress existing native matches.
        verified=tuple((t,tuple(sorted(lookup.items()))) for t,lookup in sorted(LOOKUP.items()))
        tables=_vital_tables(verified,tuple(sorted(generated.items())))
        result=recognise_vital_pair(bar,fraction,tables) if gray is None else (recognise_vital_pair(bar,fraction,tables,gray=gray) if _mask_for is None else recognise_vital_pair(bar,fraction,tables,gray=gray,_mask_for=_mask_for))
        count('vitals_candidate' if result is not None else 'vitals_abstain')
        return result
    except Exception:
        count('vitals_error');return None

def chat_candidate(row,kind,*,_mask_for=None):
    """Require existing verified words and both colour thresholds."""
    if not active() or kind not in ('xp','adena'):return None
    from chat_native import recognise
    try:
        generated={size:safe_candidates(size) for size in ('Large','Medium','Small')}
        result=recognise(row,kind,generated=generated) if _mask_for is None else recognise(row,kind,generated=generated,_mask_for=_mask_for)
        count('chat_candidate' if result is not None else 'chat_abstain')
        return result
    except Exception:
        count('chat_error');return None

def compare_chat(row,kind,expected,*,_mask_for=None,_shared_for=None,_baseline_for=None):
    if not active():return
    # Shared native glyphs run alongside the established accepted amounts.
    # They cannot change the event, even on disagreement or exception.
    if kind in ('xp','adena') and getattr(row,'ndim',None)==3:
        try:
            from chat_glyphs import reward_candidate
            from performance_stats import performance
            with performance.timed('recognition_shared_shadow'):
                shared=(_shared_for() if _shared_for is not None else
                        reward_candidate(row,kind) if _mask_for is None else reward_candidate(row,kind,_mask_for=_mask_for))
            outcome=('abstain' if shared is None else 'unconfirmed' if expected is None
                     else 'agree' if shared==expected else 'disagree')
            count('shared_glyph_'+kind+'_'+outcome)
        except Exception:
            count('shared_glyph_'+kind+'_error')
    value=chat_candidate(row,kind) if _mask_for is None else chat_candidate(row,kind,_mask_for=_mask_for)
    if value is not None:
        # The baseline is only needed to classify a generated candidate.
        # Most observations abstain; avoid a redundant full native scan.
        from chat_native import recognise
        try:baseline=(_baseline_for() if _baseline_for is not None else
                      recognise(row,kind) if _mask_for is None else recognise(row,kind,_mask_for=_mask_for))
        except Exception:baseline=None
        prefix='chat_existing_' if baseline is not None else 'chat_new_'
        count(prefix+('unconfirmed' if expected is None else 'agree' if value==expected else 'disagree'))


# Fixed diagnostic labels only; candidate data and game text never become
# counter names. This comparison is called only during evidence collection.
_PAIRED_REWARD_REASONS=frozenset(('unsupported_profile','geometry','edge_pixels','glyph_height',
    'threshold_geometry','word_layout','ambiguous_word_layout','word_bounds','grammar')+
    tuple(role+'_'+reason for role in ('context','number') for reason in
          ('unsupported_profile','geometry','non_nested','boundary','no_common_segmentation','ambiguous_segmentation')))

_EXPANDED_REASONS=_PAIRED_REWARD_REASONS | frozenset('context_'+r for r in (
    'independent_ambiguous','independent_missing','independent_conflict','not_contextual'))

def compare_paired_reward(row,kind,expected,*,_mask_for=None):
    """Observe a strict candidate without changing recognition or rewards."""
    if not active() or kind not in ('xp','adena'):return
    prefix='paired_reward_'+kind+'_'
    geometry_for=None
    reason=None
    try:
        from paired_reward_glyphs import candidate_details,reward_geometry_reader
        geometry_for=reward_geometry_reader(row,kind,_mask_for=_mask_for)
        from performance_stats import performance
        with performance.timed('recognition_paired_reward_shadow'):
            value,reason=candidate_details(row,kind,_geometry_for=geometry_for)
        if value is None:
            count(prefix+'abstain')
            count(prefix+'reason_'+(reason if reason in _PAIRED_REWARD_REASONS else 'unknown'))
        else:
            count(prefix+('unconfirmed' if expected is None else 'agree' if value==expected else 'disagree'))
    except Exception:
        count(prefix+'error')

    # Only retry the specific failed numeric segmentation; existing strict
    # successes already have their own counters. The caller is evidence-gated.
    if kind=='adena' and reason=='number_no_common_segmentation':
        compare_reviewed_yellow_digits(row,expected,_geometry_for=geometry_for)

    # Separate experimental observation of the larger historical index.
    # This method is called only from the evidence-gated tracker branch;
    # a failure in either comparison cannot suppress the other or alter
    # the already decided event.
    expanded_prefix='expanded_reward_'+kind+'_'
    try:
        from expanded_reward_shadow import candidate_details as expanded_candidate
        from performance_stats import performance
        with performance.timed('recognition_expanded_reward_shadow'):
            candidate,reason=expanded_candidate(row,kind,_geometry_for=geometry_for)
        if candidate is None:
            count(expanded_prefix+'abstain')
            count(expanded_prefix+'reason_'+(reason if reason in _EXPANDED_REASONS else 'unknown'))
        else:
            count(expanded_prefix+('unconfirmed' if expected is None else 'agree' if candidate==expected else 'disagree'))
    except Exception:
        count(expanded_prefix+'error')


def compare_reviewed_yellow_digits(row,expected,*,_geometry_for=None):
    """Count outcomes after a strict numeric abstention, never return a value."""
    if not active():return
    prefix='reviewed_yellow_digit_'
    try:
        from reviewed_yellow_shadow import numeric_candidate
        from performance_stats import performance
        with performance.timed('recognition_reviewed_yellow_digit_shadow'):
            value,reason=numeric_candidate(row,_geometry_for=_geometry_for)
        if value is None:
            count(prefix+'abstain')
            count(prefix+'reason_'+(reason if reason in _PAIRED_REWARD_REASONS else 'unknown'))
        else:
            count(prefix+('unconfirmed' if expected is None else 'agree' if value==expected else 'disagree'))
    except Exception:
        count(prefix+'error')


_ITEM_CONTEXT_REASONS=frozenset(('profile','layout','word_count','grammar')+
    tuple(role+'_'+reason for role in ('context','name') for reason in
          ('unsupported_profile','geometry','non_nested','boundary','no_common_segmentation',
           'ambiguous_segmentation','independent_ambiguous','independent_missing',
           'independent_conflict','not_contextual')))

def compare_reviewed_yellow_name(row,expected,*,_layout_for=None):
    """Evidence-only comparison after the item accounting decision."""
    if not active():return
    prefix='reviewed_yellow_name_'
    try:
        from reviewed_yellow_shadow import name_candidate
        from performance_stats import performance
        with performance.timed('recognition_reviewed_yellow_name_shadow'):
            value,reason=name_candidate(row,_layout_for=_layout_for)
        if value is None:
            count(prefix+'abstain')
            count(prefix+'reason_'+(reason if reason in _ITEM_CONTEXT_REASONS or reason=='height' else 'unknown'))
        else:
            count(prefix+('unconfirmed' if expected is None else 'agree' if value==expected else 'disagree'))
    except Exception:
        count(prefix+'error')


def compare_native_stack_composition(row,accepted,*,_layout_for=None):
    """Evidence-only stack shadow; neither quantity nor candidate is returned."""
    if not active():return
    try:
        from native_stack_shadow import compare,counters as labels
        from performance_stats import performance
        with performance.timed('recognition_native_stack_shadow'):
            results=compare(row,_layout_for=_layout_for)
        count_many(labels(results,accepted))
    except Exception:
        count('native_stack_composition_error')


def compare_native_item_composition(row,profile,accepted,*,_layout_for=None):
    """Evidence-only post-decision shadow; no candidate leaves this hook."""
    if not active() or profile not in ('item','adena'):return
    try:
        from native_item_shadow import compare,counters as labels
        from performance_stats import performance
        with performance.timed('recognition_native_composition_shadow'):
            results=compare(row,profile,_layout_for=_layout_for)
        count_many(labels(profile,results,accepted))
    except Exception:
        count('native_composition_'+profile+'_error')


def compare_item_context(row,pooled,*,_layout_for=None):
    """Aggregate agreement with a non-authorizing pooled candidate.

    Called only on evidence-enabled uncertain green singular personal
    acquisitions. Even agreement is not independently verified truth.
    No candidate, name, or amount enters the counters or return value.
    """
    if not active():return
    prefix='context_item_review_'
    try:
        from contextual_words import personal_item_context_details
        from performance_stats import performance
        with performance.timed('recognition_context_item_shadow'):
            candidate,reason=personal_item_context_details(row,_layout_for=_layout_for)
        if candidate is None:
            count(prefix+'abstain')
            count(prefix+'reason_'+(reason if reason in _ITEM_CONTEXT_REASONS else 'unknown'))
        else:count(prefix+('pooled_agree' if candidate==pooled else 'pooled_disagree'))
        if candidate is None and reason=='name_no_common_segmentation':
            compare_reviewed_green_name(row,pooled,_layout_for=_layout_for)
    except Exception:
        count(prefix+'error')


def compare_reviewed_green_name(row,pooled,*,_layout_for=None):
    """Evidence-only retry; a pooled candidate is not independent truth."""
    if not active():return
    prefix='reviewed_green_name_'
    try:
        from reviewed_colour_shadow import green_candidate
        from performance_stats import performance
        with performance.timed('recognition_reviewed_green_name_shadow'):
            value,reason=green_candidate(row,_layout_for=_layout_for)
        if value is None:
            count(prefix+'abstain')
            count(prefix+'reason_'+(reason if reason in _ITEM_CONTEXT_REASONS or reason=='height' else 'unknown'))
        else:count(prefix+('pooled_agree' if value==pooled else 'pooled_disagree'))
    except Exception:
        count(prefix+'error')


_SHOT_TOKEN_REASONS=frozenset(('verified','unsupported_profile','geometry','non_nested','boundary',
                              'no_common_segmentation','ambiguous_segmentation'))
_SHOT_LAYOUT_REASONS=frozenset(('layout','word_bounds','unresolved','grammar','candidate'))

def compare_shot_tokens(row,*,_mask_for=None):
    """Observe fixed token reasons only for an evidence-enabled withheld row."""
    if not active():return
    prefix='shot_token_review_'
    try:
        from shared_consumable import strict_shot_token_audit,_blue_layout
        from performance_stats import performance
        with performance.timed('recognition_shot_token_shadow'):
            layout=_blue_layout(row,_mask_for=_mask_for)
            candidate,reason,tokens=strict_shot_token_audit(row,_layout_for=lambda:layout)
        count(prefix+('candidate' if candidate is not None else 'abstain'))
        count(prefix+'reason_'+(reason if reason in _SHOT_LAYOUT_REASONS else 'unknown'))
        # Only bounded positional labels; neither grade spelling nor
        # arbitrary decoded characters become diagnostic counter keys.
        for i,(_,why) in enumerate(tokens[:8]):
            count(prefix+'position_'+str(i)+'_'+(why if why in _SHOT_TOKEN_REASONS else 'unknown'))
        # Only missing exact segmentation is a supported research retry.
        # Never use an overlay to resolve ambiguity or mismatched bounds.
        if (reason=='unresolved' and tokens and
                all(why in ('verified','no_common_segmentation') for _,why in tokens) and
                any(why=='no_common_segmentation' for _,why in tokens)):
            compare_reviewed_blue(row,_layout_for=lambda:layout)
    except Exception:
        count(prefix+'error')


def compare_reviewed_blue(row,*,_layout_for=None):
    """Observe a withheld blue candidate, without changing shot accounting."""
    if not active():return
    prefix='reviewed_blue_'
    try:
        from reviewed_colour_shadow import blue_candidate
        from performance_stats import performance
        with performance.timed('recognition_reviewed_blue_shadow'):
            value,reason=blue_candidate(row,_layout_for=_layout_for)
        if value is None:
            count(prefix+'abstain')
            allowed=_SHOT_TOKEN_REASONS | _SHOT_LAYOUT_REASONS | {'height'}
            count(prefix+'reason_'+(reason if reason in allowed else 'unknown'))
        else:count(prefix+'unconfirmed')
    except Exception:
        count(prefix+'error')
