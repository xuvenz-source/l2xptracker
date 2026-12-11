"""Offline native recognition comparison on independently labelled raw rows.

No OCR passes, event writes, or training. Candidate correctness is not
authority to credit a reward. Wrapped physical rows are explicitly excluded.
"""
import argparse,hashlib,json,zipfile
from collections import Counter
from pathlib import Path
from replay_diagnostic_zip import (MAX_ARCHIVE,MAX_RAW_PIXELS,validated_samples,
                                  read_png,validate_labels,load_labels)

def status(value,expected):
    return 'abstained' if value is None else 'correct' if value==expected else 'wrong'

def reward_edge_audit(row,kind,*,_mask_for=None):
    """Localize the existing edge veto without padding or deleting ink."""
    import numpy as np
    from paired_glyphs import THRESHOLDS
    from chat_native import colour_mask
    if kind not in ('xp','adena') or getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or min(row.shape[:2])<3:
        return []
    result=[]
    for threshold in THRESHOLDS[kind]:
        mask=colour_mask(row,kind,threshold) if _mask_for is None else _mask_for(threshold)
        ys=np.flatnonzero(mask.any(1));xs=np.flatnonzero(mask.any(0))
        result.append(dict(threshold=threshold,top=int(mask[0].sum()),bottom=int(mask[-1].sum()),
                           left=int(mask[:,0].sum()),right=int(mask[:,-1].sum()),
                           occupied_height=int(ys[-1]-ys[0]+1) if len(ys) else 0,
                           occupied_width=int(xs[-1]-xs[0]+1) if len(xs) else 0,
                           first_ink_row=int(ys[0]) if len(ys) else None,
                           last_ink_row=int(ys[-1]) if len(ys) else None))
    return result


def numeric_comparison(row,kind,event):
    from chat_native import recognise,reward_mask_reader
    from numeric_templates import strict_reward
    from paired_reward_glyphs import candidate_details,audit_reward_tokens,reward_geometry_reader,word_boundary_audit
    expected=(event[3],event[4]) if kind=='xp' else (event[3],)
    mask=reward_mask_reader(row,kind)
    native=recognise(row,kind,_mask_for=mask)
    strict=strict_reward(row,kind,_mask_for=mask)
    geometry=reward_geometry_reader(row,kind,_mask_for=mask)
    paired,reason=candidate_details(row,kind,_geometry_for=geometry)
    tokens,layout=audit_reward_tokens(row,kind,_geometry_for=geometry)
    positions=(3,6) if kind=='xp' else (3,)
    from contextual_glyph_replay import reward_details
    alternate,alternate_reason,alternate_tokens=reward_details(row,kind,alternate=True,_geometry_for=geometry)
    aligned,_=geometry()
    from glyph_failure_audit import reward_token_failures
    failures=None if aligned is None else reward_token_failures(*aligned,kind,tokens,alternate_tokens,localize=True)
    number_tokens=[]
    if tokens is not None:
        for pos,target in zip(positions,expected):
            value,why=tokens[pos]
            number_tokens.append(dict(position=pos,status=status(value,str(target)),reason=why))
    from numeric_threshold_audit import numeric_threshold_audit
    threshold_audit=numeric_threshold_audit(row,kind,expected,_mask_for=mask)
    reviewed={}
    if kind=='xp':
        from reviewed_xp_context import candidate as reviewed_xp_candidate
        expanded,expanded_reason=reviewed_xp_candidate(row,_geometry_for=geometry)
        reviewed=dict(reviewed_xp_context=status(expanded,expected),reviewed_xp_context_reason=expanded_reason)
    elif kind=='adena':
        from reviewed_yellow_shadow import numeric_candidate
        expanded,expanded_reason=numeric_candidate(row,_geometry_for=geometry)
        combined,combined_reason=numeric_candidate(row,_geometry_for=geometry,alternate_context=True)
        reviewed=dict(reviewed_digit=status(expanded,expected),reviewed_digit_reason=expanded_reason,
                      reviewed_digit_context=status(combined,expected),reviewed_digit_context_reason=combined_reason)
    return dict(**reviewed,native=status(native,expected),strict_large=status(None if strict is None else strict[0],expected),
                paired=status(paired,expected),paired_reason=reason,layout=layout,numeric_tokens=number_tokens,
                context_alternate=status(alternate,expected),context_reason=alternate_reason,
                numeric_threshold_audit=threshold_audit,word_failures=failures,
                boundary_audit=word_boundary_audit(row,kind,_mask_for=mask) if layout=='word_bounds' else None,
                edge_audit=reward_edge_audit(row,kind,_mask_for=mask) if layout=='edge_pixels' else None)

def item_geometry_audit(row,profile,*,_masks_for=None):
    """Describe original independent mask bounds; no alignment repair."""
    import numpy as np
    from shared_item import item_mask_reader,_item_layout_details
    from chat_native import parts
    if profile not in ('item','adena') or getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or min(row.shape[:2])<3:
        return dict(status='geometry',thresholds=[])
    masks=item_mask_reader(row,profile) if _masks_for is None else _masks_for
    _,reason=_item_layout_details(row,profile,_masks_for=masks)
    from paired_glyphs import THRESHOLDS
    results=[]
    for t,mask in zip(THRESHOLDS[profile],masks()):
        ys=np.flatnonzero(mask.any(1))
        spans=parts(mask,4)
        results.append(dict(threshold=t,top=int(mask[0].sum()),bottom=int(mask[-1].sum()),
            left=int(mask[:,0].sum()),right=int(mask[:,-1].sum()),
            first_ink_row=int(ys[0]) if len(ys) else None,
            height=int(ys[-1]-ys[0]+1) if len(ys) else 0,
            word_widths=[b-a for a,b in spans],
            gaps=[b-c for (_,c),(b,_) in zip(spans,spans[1:])]))
    return dict(status=reason,thresholds=results)


def item_profile_comparison(row,event,profile):
    from shared_item import item_candidate_details,strict_item_candidate,item_layout_reader,item_mask_reader
    from contextual_glyph_replay import personal_item_context_details
    masks=item_mask_reader(row,profile)
    layout=item_layout_reader(row,profile,_masks_for=masks)
    candidate,reason=item_candidate_details(row,profile,_masks_for=masks)
    expected=tuple(event[1:4])
    claim=None if candidate is None else candidate[1][1]
    strict=strict_item_candidate(row,profile,candidate,_layout_for=layout) if candidate is not None else None
    alternate,why=personal_item_context_details(row,profile,_layout_for=layout)
    from glyph_failure_audit import word_failures
    aligned=layout()
    failures=None if aligned is None else word_failures(*aligned,profile,prefix_count=3,localize=True)
    reviewed={}
    if profile=='adena':
        from reviewed_yellow_shadow import name_candidate
        expanded,expanded_reason=name_candidate(row,_layout_for=layout)
        reviewed=dict(reviewed_yellow_name=status(expanded,expected),reviewed_yellow_name_reason=expanded_reason)
    elif profile=='item':
        from reviewed_colour_shadow import green_candidate
        expanded,expanded_reason=green_candidate(row,_layout_for=layout)
        reviewed=dict(reviewed_green_name=status(expanded,expected),reviewed_green_name_reason=expanded_reason)
    return dict(**reviewed,pooled=status(claim,expected),pooled_reason=reason,
                strict=status(claim if strict is not None else None,expected),
                context_alternate=status(alternate,expected),context_reason=why,
                word_failures=failures,geometry_audit=item_geometry_audit(row,profile,_masks_for=masks) if aligned is None else None)

def item_comparison(row,event):
    """Keep green and yellow acquisition candidates separate; do not select
    a reader based on the expected item name or a successful candidate."""
    green=item_profile_comparison(row,event,'item')
    yellow=item_profile_comparison(row,event,'adena')
    return dict(green, reviewed_yellow_name=yellow['reviewed_yellow_name'],
                reviewed_yellow_name_reason=yellow['reviewed_yellow_name_reason'],
                yellow_pooled=yellow['pooled'],yellow_strict=yellow['strict'],
                yellow_context_alternate=yellow['context_alternate'],
                yellow_profile=yellow)

def shot_comparison(row,event):
    from shared_consumable import candidate_details,_blue_layout,strict_shot_token_audit
    layout=_blue_layout(row)
    candidate=candidate_details(row,_layout_for=lambda:layout)
    canonical=None if candidate is None else candidate[1]
    expected='Use '+event[2]+'.'
    strict,reason,tokens=strict_shot_token_audit(row,_layout_for=lambda:layout)
    from glyph_failure_audit import word_failures
    failures=None
    if layout is not None:
        low,high,lo,hi=layout
        if lo==hi:failures=word_failures(low,high,lo,'consumable',prefix_count=1,paired_results=tokens,localize=True)
    from reviewed_colour_shadow import blue_candidate
    reviewed,reviewed_reason=blue_candidate(row,_layout_for=lambda:layout)
    return dict(reviewed_blue=status(reviewed,expected),reviewed_blue_reason=reviewed_reason,pooled=status(canonical,expected),
                strict=status(canonical if candidate is not None and candidate[2] is True else None,expected),
                paired_line=status(strict,expected),paired_reason=reason,
                token_reasons=[dict(position=i,reason=why) for i,(_,why) in enumerate(tokens)],
                word_failures=failures)

# Fixed reader names prevent report keys from depending on OCR text or labels.
READERS={
    'xp':('native','strict_large','paired','context_alternate','reviewed_xp_context'),
    'adena':('native','strict_large','paired','context_alternate','reviewed_digit','reviewed_digit_context'),
    'item':('pooled','strict','context_alternate','yellow_pooled','yellow_strict','yellow_context_alternate','reviewed_yellow_name','reviewed_green_name'),
    'consumable':('pooled','strict','paired_line','reviewed_blue'),
}
BASELINES={
    'xp':('paired','context_alternate'),
    'adena':('paired','context_alternate'),
    'item':('strict','context_alternate'),
    'consumable':('strict','paired_line'),
}
OUTCOMES=('correct','wrong','abstained','unavailable')

def comparison_summary(rows):
    """Count paired outcomes on the same labelled rows, not separate rates.

    An unavailable image or missing reader result is not an abstention.
    Never infer correctness from reader agreement or count a recovered
    wrong candidate as a newly readable row.
    """
    readers=[];transitions=[]
    for kind,names in READERS.items():
        cohort=[r for r in rows if r.get('kind')==kind]
        if not cohort:continue
        def outcome(row,reader):
            value=row.get('comparison',{}).get(reader) if row.get('status')=='compared' else None
            return value if value in OUTCOMES else 'unavailable'
        for name in names:
            counts=Counter(outcome(r,name) for r in cohort)
            readers.append(dict(kind=kind,reader=name,rows=len(cohort),
                                **{key:counts[key] for key in OUTCOMES}))
        baseline,alternate=BASELINES[kind]
        pairs=Counter((outcome(r,baseline),outcome(r,alternate)) for r in cohort)
        transitions.append(dict(kind=kind,baseline=baseline,alternate=alternate,
                                rows=len(cohort),
                                comparable=sum(n for (a,b),n in pairs.items() if 'unavailable' not in (a,b)),
                                counts=[dict(baseline=a,alternate=b,count=pairs[a,b])
                                        for a in OUTCOMES for b in OUTCOMES if pairs[a,b]]))
    return dict(readers=readers,transitions=transitions)

def reader_transitions(rows,pairs):
    """One outcome matrix policy for fixed, independently scored readers."""
    result=[]
    for kind,baseline,alternate in pairs:
        cohort=[r for r in rows if r.get('kind')==kind]
        if not cohort:continue
        def outcome(row,reader):
            value=row.get('comparison',{}).get(reader) if row.get('status')=='compared' else None
            return value if value in OUTCOMES else 'unavailable'
        counts=Counter((outcome(r,baseline),outcome(r,alternate)) for r in cohort)
        result.append(dict(kind=kind,baseline=baseline,alternate=alternate,rows=len(cohort),
            comparable=sum(n for (a,b),n in counts.items() if 'unavailable' not in (a,b)),
            counts=[dict(baseline=a,alternate=b,count=counts[a,b])
                    for a in OUTCOMES for b in OUTCOMES if counts[a,b]]))
    return result


def reviewed_colour_summary(rows):
    """Compare the fixed blue/green overlays on the same labelled rows."""
    return reader_transitions(rows,(('consumable','paired_line','reviewed_blue'),
                                    ('item','context_alternate','reviewed_green_name')))


def reviewed_xp_summary(rows):
    """Compare context-only XP overlays; missing outcomes are not abstentions."""
    return reader_transitions(rows,(('xp','context_alternate','reviewed_xp_context'),))


def numeric_composition_summary(rows):
    """Compare all four fixed policies on each independently labelled cash row."""
    cohort=[r for r in rows if r.get('kind')=='adena']
    names=('paired','context_alternate','reviewed_digit','reviewed_digit_context')
    def outcomes(row):
        comparison=row.get('comparison',{}) if row.get('status')=='compared' else {}
        return tuple(comparison.get(name) if comparison.get(name) in OUTCOMES else 'unavailable'
                     for name in names)
    counts=Counter(outcomes(row) for row in cohort)
    return dict(readers=list(names),rows=len(cohort),
                comparable=sum(n for key,n in counts.items() if 'unavailable' not in key),
                counts=[dict(zip(names,key),count=n) for key,n in sorted(counts.items())])


def reviewed_shape_summary(rows):
    """Score fixed 1716 shadow readers on independently labelled rows.

    Full offline comparisons run even when the live evidence-only
    shadow would not be scheduled. Do not treat a skipped live shadow
    as an unreadable result or claim that training rows are held-out.
    """
    return reader_transitions(rows,(('adena','paired','reviewed_digit'),
                                    ('item','yellow_context_alternate','reviewed_yellow_name')))


# Closed categories: never turn arbitrary label text into report keys.
GEOMETRY_STATES=('legacy_unavailable','invalid','inconsistent','partial','consistent')
TOKEN_ROLES=('number','context','prefix','body')
THRESHOLD_STATES=('missing','unique','ambiguous')
THRESHOLD_RELATIONS=('agree','conflict','not_comparable')
FAILURE_REASONS=('geometry','non_nested','boundary','unsupported_profile',
                 'no_common_segmentation','ambiguous_segmentation',
                 'unsupported_weak_edges','independent_path_conflict')


def glyph_coverage_summary(rows):
    """Separate token failure cohorts, geometry and unavailable comparisons.

    Item colour profiles remain distinct: the same physical row can appear
    in both profile cohorts. A missing token audit does not imply success.
    """
    profiles=(('xp','xp',None),('adena','adena',None),
              ('item','green',None),('item','yellow','yellow_profile'),
              ('consumable','blue',None))
    geometry=[];tokens=[]
    for kind in READERS:
        cohort=[r for r in rows if r.get('kind')==kind]
        if not cohort:continue
        states=Counter()
        for row in cohort:
            state=row.get('capture_geometry')
            states[state if row.get('status')=='compared' and state in GEOMETRY_STATES
                   else 'unavailable']+=1
        geometry.append(dict(kind=kind,rows=len(cohort),
            **{key:states[key] for key in (*GEOMETRY_STATES,'unavailable')}))
    for kind,profile,nested in profiles:
        cohort=[r for r in rows if r.get('kind')==kind]
        if not cohort:continue
        audited=0;failed_rows=0;counts=Counter()
        for row in cohort:
            if row.get('status')!='compared':continue
            comparison=row.get('comparison',{})
            if nested is not None:comparison=comparison.get(nested,{})
            failures=comparison.get('word_failures')
            if not isinstance(failures,list):continue
            audited+=1
            failed_rows+=bool(failures)
            for failure in failures:
                role=failure.get('role')
                role=role if role in TOKEN_ROLES else 'other'
                reason=failure.get('paired_reason')
                reason=reason if reason in FAILURE_REASONS else 'other'
                threshold=failure.get('thresholds',{})
                low=threshold.get('low');high=threshold.get('high')
                relation=threshold.get('relation')
                counts[(role,reason,low if low in THRESHOLD_STATES else 'unavailable',
                        high if high in THRESHOLD_STATES else 'unavailable',
                        relation if relation in THRESHOLD_RELATIONS else 'unavailable')]+=1
        tokens.append(dict(kind=kind,profile=profile,rows=len(cohort),
            audited_rows=audited,unavailable_rows=len(cohort)-audited,
            rows_with_failed_tokens=failed_rows,failed_tokens=sum(counts.values()),
            categories=[dict(role=role,reason=reason,low=low,high=high,relation=relation,count=n)
                        for (role,reason,low,high,relation),n in sorted(counts.items())]))
    return dict(capture_geometry=geometry,token_profiles=tokens,
        scope='Independently labelled personal reward rows eligible for comparison. Token counts cover failed strict tokens only. Missing token audit is unavailable, not verified. Green and yellow profiles overlap; do not sum their row totals.')


def capture_geometry_status(sample,row_shape):
    """Validate optional batch provenance separately from reader outcomes.

    A consistent batch does not identify an exact row index or prove the
    physical text was complete. Missing legacy metadata is not a failure.
    """
    if 'capture_batch' not in sample:return 'legacy_unavailable'
    from ocr_evidence import capture_batch_provenance
    from chat_style import row_bounds
    segments=sample['capture_batch']
    physical=sample.get('physical_rows',1)
    try:
        if type(physical) is not int or physical not in (1,2):return 'invalid'
        if not isinstance(segments,list) or not 1<=len(segments)<=2:return 'invalid'
        h,w,channels=row_shape
        if channels!=3 or h%physical:return 'invalid'
        contexts=[]
        for segment in segments:
            count=segment['physical_rows']
            if segment.get('geometry','missing') is None:
                if set(segment)!={'physical_rows','geometry'}:return 'invalid'
                contexts.append((count,None));continue
            if set(segment)!={'physical_rows','captured','configured_pitch','alignment','bottom_clipped','height','width'}:return 'invalid'
            contexts.append((count,(segment['captured'],segment['configured_pitch'],segment['alignment'],
                                    segment['bottom_clipped'],segment['height'],segment['width'])))
        if capture_batch_provenance(contexts) is None:return 'invalid'
        if sum(count for count,_ in contexts)<physical:return 'inconsistent'
        for count,context in contexts:
            if context is None:continue
            _,_,(pitch,phase,_),_,height,width=context
            start,end=row_bounds(height,pitch,phase)
            if pitch!=h//physical or width!=w or count>(end-start)//pitch:return 'inconsistent'
        return 'partial' if any(c is None for _,c in contexts) else 'consistent'
    except (KeyError,TypeError,ValueError,IndexError):return 'invalid'


def audit_archive(path,labels):
    path=Path(path)
    if not 0<path.stat().st_size<=MAX_ARCHIVE:raise ValueError('Unsupported diagnostic archive size')
    results=[]
    with path.open('rb') as source,zipfile.ZipFile(source) as archive:
        source.seek(0);digest=hashlib.file_digest(source,'sha256').hexdigest()
        _,samples,folders=validated_samples(archive)
        reviewed=validate_labels(labels,digest,folders)
        for sample in samples:
            folder=sample['folder'];label=reviewed.get(folder)
            result=dict(row=folder)
            if label is None:result['status']='unlabelled'
            elif label['state']!='reward':result['status']='not_reward_label'
            elif label['event'][1]!='You':result['status']='non_personal'
            elif type(sample.get('physical_rows',1)) is not int or sample.get('physical_rows',1)!=1:
                result['status']='unsupported_wrapped'
            else:
                event=label['event'];kind=event[0];result['kind']=kind
                try:
                    row=read_png(archive,folder+'/raw.png','RGB',MAX_RAW_PIXELS)
                    if sample.get('row_shape')!=list(row.shape):raise ValueError('Shape mismatch')
                    if kind in ('xp','adena'):comparison=numeric_comparison(row,kind,event)
                    elif kind=='item':comparison=item_comparison(row,event)
                    else:comparison=shot_comparison(row,event)
                    result.update(status='compared',comparison=comparison,
                                  capture_geometry=capture_geometry_status(sample,row.shape))
                except (ValueError,KeyError,OSError,TypeError,IndexError):
                    result['status']='unavailable'
            results.append(result)
    counts=Counter((r.get('kind','unclassified'),r['status']) for r in results)
    return dict(schema=1,scope='Independent semantic labels score candidate readers only. No credit authority, OCR votes, text, amounts, names or pixels in output.',
                rows=len(results),counts=[dict(kind=k,status=s,count=n) for (k,s),n in sorted(counts.items())],
                comparison_summary=comparison_summary(results),reviewed_shape_transitions=reviewed_shape_summary(results),
                reviewed_colour_transitions=reviewed_colour_summary(results),
                reviewed_xp_transitions=reviewed_xp_summary(results),
                numeric_composition=numeric_composition_summary(results),glyph_coverage=glyph_coverage_summary(results),details=results)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive');p.add_argument('--labels',required=True)
    args=p.parse_args()
    print(json.dumps(audit_archive(args.archive,load_labels(args.labels)),indent=2))

if __name__=='__main__':main()
