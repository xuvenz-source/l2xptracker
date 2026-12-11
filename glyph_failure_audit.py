"""Offline diagnosis of failed exact word verification, never a reader.

Report only whether each threshold can independently spell all ink.
No expected label, selected spelling, training or live reward authority.
"""
from glyph_core import distinct_spellings
from paired_glyphs import THRESHOLDS,nested_word_masks,profile_index,paired_word_details


def threshold_failure(low,high,profile,*,max_gap=3,localize=False):
    """Separate missing coverage, ambiguity, and cross-threshold disagreement."""
    if profile not in THRESHOLDS:
        return dict(reason='unsupported_profile')
    if type(max_gap) is not int or max_gap not in (3,4):return dict(reason='geometry')
    masks,reason=nested_word_masks(low,high)
    if masks is None:
        return dict(reason=reason)
    low,high=masks
    if not all(mask[:,0].any() and mask[:,-1].any() for mask in (low,high)):
        return dict(reason='boundary')
    t1,t2=THRESHOLDS[profile]
    low_index=profile_index(profile,t1,low.shape[0])
    high_index=profile_index(profile,t2,high.shape[0])
    a=distinct_spellings(low,low_index,ordered_widths=True,max_gap=max_gap)
    b=distinct_spellings(high,high_index,ordered_widths=True,max_gap=max_gap)
    def state(paths):
        return 'missing' if not paths else 'unique' if len(paths)==1 else 'ambiguous'
    if len(a)==len(b)==1:
        relation='agree' if a==b else 'conflict'
    else:
        relation='not_comparable'
    report=dict(reason='compared',low=state(a),high=state(b),relation=relation)
    if localize and (not a or not b):
        from glyph_frontier import segmentation_frontier
        report['frontier']={}
        for side,paths,mask,index in (('low',a,low,low_index),('high',b,high,high_index)):
            if not paths:report['frontier'][side]=segmentation_frontier(mask,index,max_gap=max_gap)
    return report


def word_failures(low,high,spans,profile,*,prefix_count=0,paired_results=None,localize=False):
    """Describe each failed token; strict successes need no further search.

    The caller supplies a validated aligned layout. No geometry repair or
    alternate candidate is produced, including for a uniquely read word.
    """
    if paired_results is not None and len(paired_results)!=len(spans):
        raise ValueError('Token count mismatch')
    failures=[]
    for i,(a,b) in enumerate(spans):
        lo,hi=low[:,a:b],high[:,a:b]
        value,reason=(paired_word_details(lo,hi,profile) if paired_results is None
                      else paired_results[i])
        if value is not None:continue
        failures.append(dict(position=i,role='prefix' if i<prefix_count else 'body',
                             paired_reason=reason,thresholds=threshold_failure(lo,hi,profile,**({'localize':True} if localize else {}))))
    return failures


def reward_token_failures(low,high,spans,profile,paired_results,alternate_results,*,localize=False):
    """Localize every failed numeric/context token after common geometry.

    The context alternate is scored for coverage only. Exact strings are
    never included, and a numeric token cannot acquire a contextual vote.
    """
    from paired_reward_glyphs import _numeric_position,PATTERNS
    if profile not in PATTERNS:raise ValueError('Unsupported reward profile')
    if len(spans)!=len(paired_results) or len(spans)!=len(alternate_results):
        raise ValueError('Token count mismatch')
    result=[]
    for i,(a,b) in enumerate(spans):
        value,reason=paired_results[i];alternate,why=alternate_results[i]
        numeric=_numeric_position(profile,i)
        if numeric and (value,reason)!=(alternate,why):
            raise ValueError('Numeric comparison changed strict token')
        if value is not None:continue
        result.append(dict(position=i,role='number' if numeric else 'context',
            paired_reason=reason,alternate_reason=why,alternate_readable=alternate is not None,
            thresholds=threshold_failure(low[:,a:b],high[:,a:b],profile,max_gap=4 if numeric else 3,
                                         **({'localize':True} if localize else {}))))
    return result
