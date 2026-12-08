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
    alternate,alternate_reason,_=reward_details(row,kind,alternate=True,_geometry_for=geometry)
    number_tokens=[]
    if tokens is not None:
        for pos,target in zip(positions,expected):
            value,why=tokens[pos]
            number_tokens.append(dict(position=pos,status=status(value,str(target)),reason=why))
    return dict(native=status(native,expected),strict_large=status(None if strict is None else strict[0],expected),
                paired=status(paired,expected),paired_reason=reason,layout=layout,numeric_tokens=number_tokens,
                context_alternate=status(alternate,expected),context_reason=alternate_reason,
                boundary_audit=word_boundary_audit(row,kind,_mask_for=mask) if layout=='word_bounds' else None)

def item_comparison(row,event):
    from shared_item import item_candidate_details,strict_item_candidate,item_layout_reader,item_mask_reader
    from contextual_glyph_replay import personal_item_context_details
    masks=item_mask_reader(row,'item')
    layout=item_layout_reader(row,'item',_masks_for=masks)
    candidate,reason=item_candidate_details(row,'item',_masks_for=masks)
    expected=tuple(event[1:4])
    claim=None if candidate is None else candidate[1][1]
    strict=strict_item_candidate(row,'item',candidate,_layout_for=layout) if candidate is not None else None
    alternate,why=personal_item_context_details(row,_layout_for=layout)
    return dict(pooled=status(claim,expected),pooled_reason=reason,
                strict=status(claim if strict is not None else None,expected),
                context_alternate=status(alternate,expected),context_reason=why)

def shot_comparison(row,event):
    from shared_consumable import candidate_details,_blue_layout,strict_shot_token_audit
    layout=_blue_layout(row)
    candidate=candidate_details(row,_layout_for=lambda:layout)
    canonical=None if candidate is None else candidate[1]
    expected='Use '+event[2]+'.'
    strict,reason,tokens=strict_shot_token_audit(row,_layout_for=lambda:layout)
    return dict(pooled=status(canonical,expected),
                strict=status(canonical if candidate is not None and candidate[2] is True else None,expected),
                paired_line=status(strict,expected),paired_reason=reason,
                token_reasons=[dict(position=i,reason=why) for i,(_,why) in enumerate(tokens)])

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
                    result.update(status='compared',comparison=comparison)
                except (ValueError,KeyError,OSError,TypeError,IndexError):
                    result['status']='unavailable'
            results.append(result)
    counts=Counter((r.get('kind','unclassified'),r['status']) for r in results)
    return dict(schema=1,scope='Independent semantic labels score candidate readers only. No credit authority, OCR votes, text, amounts, names or pixels in output.',
                rows=len(results),counts=[dict(kind=k,status=s,count=n) for (k,s),n in sorted(counts.items())],details=results)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive');p.add_argument('--labels',required=True)
    args=p.parse_args()
    print(json.dumps(audit_archive(args.archive,load_labels(args.labels)),indent=2))

if __name__=='__main__':main()
