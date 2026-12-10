"""Offline exact reward failure inspection; never a recognition fallback.

Report each threshold separately, including the SP field even when an
earlier XP word fails. Pixel signatures are local research output only.
No expected value is used to select a layout or infer a digit.
"""
import numpy as np
from small_reward import (THRESHOLDS,PATTERNS,adena_word_layouts,
                          small_xp_library,small_adena_library)
from chat_native import colour_mask,parts,signature

def inspect_mask(mask,kind,threshold):
    if kind not in THRESHOLDS or threshold not in THRESHOLDS[kind]:
        raise ValueError('Unsupported reward profile')
    if (not isinstance(mask,np.ndarray) or mask.dtype!=bool or mask.ndim!=2
            or not (14 if kind=='xp' else 11)<=mask.shape[0]<=40
            or not 30<=mask.shape[1]<=2048):
        return dict(status='geometry',fields=[])
    if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():
        return dict(status='edge_pixels',fields=[])
    ys=np.flatnonzero(mask.any(1))
    if not len(ys) or int(ys[-1]-ys[0])+1!=(12 if kind=='xp' else 9):
        return dict(status='glyph_height',fields=[])
    if kind=='xp':
        pattern=PATTERNS[kind]
        words=parts(mask,5)
        if len(words)!=len(pattern) or any(not 5<=b-c<=9 for (_,c),(b,_) in zip(words,words[1:])):
            return dict(status='word_spacing',fields=[])
        fields={3:'xp',6:'sp'}
        data=small_xp_library(threshold)
        from xp_exact17 import digits as consolidated_digits,grouped_number,number,word_labels
        exact_digits=consolidated_digits(threshold)
        exact_words=word_labels(threshold)
    else:
        layouts=adena_word_layouts(mask)
        if len(layouts)!=1:return dict(status='word_spacing',fields=[])
        words=layouts[0]
        pattern=('You','have',('earned','obtained'),None,'Adena.')
        fields={3:'adena'}
        data=small_adena_library(threshold)
    results=[];context=[]
    for i,(label,(a,b)) in enumerate(zip(pattern,words)):
        word=mask[:,a:b]
        if label is not None:
            labels=label if isinstance(label,tuple) else (label,)
            sig=signature(word)
            matches=[k for k in labels if sig in data.get('w:'+k,())]
            row=dict(position=i,expected=list(labels),matches=matches)
            if kind=='xp':row['consolidated_labels']=sorted(exact_words.get(sig,()))
            context.append(row)
            continue
        extra={}
        if kind=='xp':
            body=word[ys[0]:ys[-1]+1]
            # Use the same exact consolidated segmentation as the live XP
            # reader, but expose a field result even if context words fail.
            value=(grouped_number(body,exact_digits) if i==3 else
                   None if body[9:].any() else number(body[:9],exact_digits))
            extra=dict(consolidated_exact_text=None if value is None else str(value),
                       comma_ink=bool(body[9:].any()))
        digits=parts(word,1)
        if not 1<=len(digits)<=7 or any(not 1<=b2-c<=4 for (_,c),(b2,_) in zip(digits,digits[1:])):
            results.append(dict(field=fields[i],status='digit_spacing',digits=[],**extra));continue
        details=[]
        for left,right in digits:
            sig=signature(word[:,left:right])
            valid=sig is not None and sig[0].startswith('9x')
            choices=[d for d in '0123456789' if sig in data.get('d:'+d,())] if valid else []
            status=('digit_height' if not valid else 'unknown' if not choices else
                    'ambiguous' if len(choices)>1 else 'exact')
            details.append(dict(left=a+left,right=a+right,status=status,choices=choices,
                                signature=None if sig is None else [sig[0],format(sig[1],'x')]))
        value=''.join(d['choices'][0] for d in details) if all(d['status']=='exact' for d in details) else None
        status='unresolved' if value is None else 'leading_zero' if len(value)>1 and value.startswith('0') else 'exact'
        results.append(dict(field=fields[i],status=status,digits=details,
                            exact_text=value if status=='exact' else None,**extra))
    return dict(status='inspected',fields=results,context=context)

def inspect_observed_fields(masks,kind,*,latest=False,reviewed=False,followup=False,staged=False,coverage=None,sample_id=None):
    """Compare numeric fields on aligned masks, without a word/grammar claim."""
    from observed_numeric_pairs import decode_field
    if kind not in THRESHOLDS or len(masks)!=2:return dict(status='geometry',fields=[])
    low,high=masks
    if (not isinstance(low,np.ndarray) or not isinstance(high,np.ndarray)
            or low.dtype!=bool or high.dtype!=bool or low.ndim!=2 or low.shape!=high.shape
            or not (14 if kind=='xp' else 11)<=low.shape[0]<=40
            or not 30<=low.shape[1]<=2048):
        return dict(status='geometry',fields=[])
    if np.any(high & ~low):return dict(status='non_nested',fields=[])
    bounds=[];layouts=[]
    for mask in masks:
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():
            return dict(status='edge_pixels',fields=[])
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1!=(12 if kind=='xp' else 9):
            return dict(status='glyph_height',fields=[])
        bounds.append((int(ys[0]),int(ys[-1])+1))
        if kind=='xp':
            words=parts(mask,5)
            if len(words)!=8 or any(not 5<=b-c<=9 for (_,c),(b,_) in zip(words,words[1:])):
                return dict(status='word_spacing',fields=[])
            layouts.append(words)
        else:
            candidates=adena_word_layouts(mask)
            if len(candidates)!=1:return dict(status='word_spacing',fields=[])
            layouts.append(candidates[0])
    if bounds[0]!=bounds[1] or layouts[0]!=layouts[1]:
        return dict(status='threshold_geometry',fields=[])
    top,bottom=bounds[0]
    fields=[]
    for i,field in (((3,'xp'),(6,'sp')) if kind=='xp' else ((3,'adena'),)):
        a,b=layouts[0][i]
        lo,hi=(m[top:bottom,a:b] for m in masks)
        row=dict(field=field,width=b-a)
        modes=('baseline','temporal')+ (('expanded_06357',) if latest or reviewed or followup or staged else ())
        if reviewed or followup or staged:modes+=('reviewed_06357',)
        if followup or staged:modes+=('followup_06357',)
        if staged:modes+=('staged_06359',)
        for mode in modes:
            if field=='sp' and lo[9:].any():value,reason=None,'descender_ink'
            elif mode=='staged_06359':
                from staged_field_replay import decode_numeric
                value,reason=decode_numeric(lo[:9] if field=='sp' else lo,hi[:9] if field=='sp' else hi,field)
            else:
                value,reason=decode_field(lo[:9] if field=='sp' else lo,
                                          hi[:9] if field=='sp' else hi,
                                          field,temporal=mode=='temporal',latest=mode=='expanded_06357',
                                          reviewed=mode=='reviewed_06357',followup=mode=='followup_06357')
            row[mode]=dict(value=value,reason=reason)
        if coverage is not None:
            if field=='sp' and lo[9:].any():
                coverage.inspect(lo[:9],hi[:9],field,sample_id=sample_id,result=(None,'descender_ink'))
            else:
                latest_result=row.get('followup_06357')
                result=None if latest_result is None else (latest_result['value'],latest_result['reason'])
                coverage.inspect(lo[:9] if field=='sp' else lo,hi[:9] if field=='sp' else hi,
                                 field,sample_id=sample_id,result=result)
        if (latest or reviewed or followup) and not (field=='sp' and lo[9:].any()):
            from numeric_pair_gap_audit import inspect_field
            row['pair_gaps']=inspect_field(lo[:9] if field=='sp' else lo,
                                           hi[:9] if field=='sp' else hi,field)
            if followup:
                row['followup_pair_gaps']=inspect_field(lo[:9] if field=='sp' else lo,
                    hi[:9] if field=='sp' else hi,field,followup=True)
        fields.append(row)
    return dict(status='inspected',fields=fields,
                scope='Aligned field comparison; surrounding words not authorized.')


def inspect_reward(row,kind):
    if (kind not in THRESHOLDS or not isinstance(row,np.ndarray) or row.dtype!=np.uint8
            or row.ndim!=3 or row.shape[2]!=3 or not 11<=row.shape[0]<=40
            or not 30<=row.shape[1]<=2048):
        return dict(status='geometry',thresholds=[])
    masks=tuple(colour_mask(row,kind,t) for t in THRESHOLDS[kind])
    return dict(status='inspected',thresholds=[
        dict(threshold=t,**inspect_mask(mask,kind,t)) for t,mask in zip(THRESHOLDS[kind],masks)],
        observed_fields=inspect_observed_fields(masks,kind),scope='Offline exact shapes only; not accepted rewards.')
