"""Independent labels and conservative target-name replay metrics."""
import argparse,json,hashlib,re
from collections import Counter
from target_evidence import read_evidence,read_bundle_evidence,check_archive_size,MAX_CONTAINER_BYTES,MAX_BYTES
from target_tracking import clean_target,name_crop,read_target_name,target_name_mask_details


def _validated_labels(labels,samples):
    if not isinstance(labels,dict):raise ValueError('Invalid target labels')
    ids={str(m['id']) for m,_ in samples}
    if set(labels)-ids:raise ValueError('Unknown target evidence label ID')
    result={}
    for key,label in labels.items():
        if not isinstance(label,dict) or label.get('state') not in ('target','no_target','unreadable'):
            raise ValueError('Invalid target evidence label')
        state=label['state'];expected=None
        if state=='target':
            expected=clean_target(label.get('name'))
            if expected is None:raise ValueError('Target label requires a valid name')
        elif label.get('name') is not None:raise ValueError('Non-target labels cannot have a name')
        result[key]=(state,expected)
    return result

def _bound_samples(path,document,bundle):
    """Read the exact hashed archive descriptor, including embedded evidence."""
    if (not isinstance(document,dict) or set(document)!={'schema','sha256','labels'}
            or type(document['schema']) is not int or document['schema']!=1
            or not isinstance(document['sha256'],str)
            or not re.fullmatch('[0-9a-f]{64}',document['sha256'])):
        raise ValueError('Invalid bound target label document')
    with open(path,'rb') as source:
        check_archive_size(source,MAX_CONTAINER_BYTES if bundle else 2*MAX_BYTES)
        if hashlib.file_digest(source,'sha256').hexdigest()!=document['sha256']:
            raise ValueError('Target label archive digest mismatch')
        source.seek(0)
        samples=read_bundle_evidence(source) if bundle else read_evidence(source)
    return samples,document['labels']

def replay(path,labels,reader=read_target_name,*,bundle=False,native_only=False):
    """Labels: {sample_id: {'state': 'target|no_target|unreadable', 'name': ...}}.

    Unlabeled frames are reported separately; abstention is not a correct
    name read. A no-target label measures false name acceptance, not proof
    that the current reader has an absence classifier.
    """
    bound=isinstance(labels,dict) and any(k in labels for k in ('schema','sha256','labels'))
    if bound:samples,labels=_bound_samples(path,labels,bundle)
    else:samples=read_bundle_evidence(path) if bundle else read_evidence(path)
    labels=_validated_labels(labels,samples)
    if native_only:
        from reviewed_target_glyphs import analyze_profiles
        from reviewed_target_glyphs8 import analyze as analyze_eight
        from observed_target_pairs import analyze as observed_target
        from target_pairs_06357 import analyze as narrow_target
        from target_bar_audit import _inspect_with_layout,inspect_red_geometry
        from glyph_core import ink_bounds
    counts=Counter();details=[];threshold_counts=Counter();geometry_counts=Counter()
    pair_keys={};native_coverage=Counter();bar_counts=Counter()
    raw_bar_counts=Counter();height_counts=Counter();presence_matrix=Counter()
    eight_counts=Counter();eight_reasons=Counter();eight_bar_counts=Counter()
    observed_counts=Counter();observed_reasons=Counter()
    narrow_counts=Counter();narrow_reasons=Counter()
    native_reasons=Counter();word_results=Counter();names=Counter();pair_labels={}
    temporal_reasons=Counter();temporal_runs=Counter();temporal_word_results=Counter();temporal_counts=Counter()
    for meta,frame in samples:
        key=str(meta['id'])
        if key not in labels:
            counts['unlabeled']+=1;continue
        state,expected=labels[key]
        crop=name_crop(frame,meta['name'])
        # The existing two OCR votes may receive identical prepared masks.
        # This is a diagnostic observation, not a changed acceptance policy.
        masks,geometry=target_name_mask_details(crop)
        geometry_counts[state,geometry]+=1
        threshold_status=('unavailable' if masks is None else
                          'identical' if (masks[0]==masks[1]).all() else 'distinct')
        threshold_counts[state,threshold_status]+=1
        extra={}
        if native_only:
            if state=='target':names[expected]+=1
            raw=inspect_red_geometry(frame,meta['name'])
            raw_bar_counts[state,raw['status']]+=1
            height_pair=tuple(ink_bounds(mask)[1]-ink_bounds(mask)[0] for mask in masks) if masks is not None else ()
            height_counts[state,height_pair]+=1
            extra.update(raw_bar_status=raw['status'],name_ink_heights=list(height_pair))
            if 'columns' in raw:extra['raw_bar_witness_columns']=raw['columns']
            if masks is not None:
                import numpy as np
                pair_key=tuple((mask.shape,np.packbits(mask).tobytes()) for mask in masks)
                pair_keys.setdefault(state,set()).add(pair_key)
                pair_labels.setdefault(pair_key,set()).add((state,expected))
            baseline,temporal=analyze_profiles(masks,geometry)
            eight=analyze_eight(masks,geometry)
            for mode in ('baseline','temporal'):
                observed=observed_target(masks,geometry,temporal=mode=='temporal')
                actual_pair=observed['candidate']
                outcome=('target_abstained' if actual_pair is None else 'target_correct' if actual_pair==expected else 'target_wrong') if state=='target' else state+('_abstained' if actual_pair is None else '_false_name')
                observed_counts[mode,outcome]+=1
                observed_reasons[mode,state,observed['reason']]+=1
                extra['observed_'+mode+'_actual']=actual_pair
                extra['observed_'+mode+'_reason']=observed['reason']
            for mode in ('baseline','expanded','reviewed','followup'):
                narrow=narrow_target(masks,geometry,expanded=mode=='expanded',reviewed=mode=='reviewed',followup=mode=='followup')
                candidate=narrow['candidate']
                outcome=('target_abstained' if candidate is None else 'target_correct' if candidate==expected else 'target_wrong') if state=='target' else state+('_abstained' if candidate is None else '_false_name')
                narrow_counts[mode,outcome]+=1
                narrow_reasons[mode,state,narrow['reason']]+=1
                extra['narrow_'+mode+'_actual']=candidate
                extra['narrow_'+mode+'_reason']=narrow['reason']
            eight_actual=clean_target(eight['actual'])
            eight_reasons[state,eight['reason']]+=1
            if state=='target':eight_outcome='target_abstained' if eight_actual is None else 'target_correct' if eight_actual==expected else 'target_wrong'
            else:eight_outcome=state+('_abstained' if eight_actual is None else '_false_name')
            eight_counts[eight_outcome]+=1
            eight_bar=_inspect_with_layout(frame,meta['name'],eight['coverage']['status'])
            eight_bar_counts[state,eight_bar['status']]+=1
            extra.update(eight_actual=eight_actual,eight_reason=eight['reason'],eight_bar_status=eight_bar['status'])
            report=baseline['coverage']
            bar=_inspect_with_layout(frame,meta['name'],report['status'])
            bar_counts[state,bar['status']]+=1
            presence_matrix[state,report['status'],raw['status']]+=1
            for word in report['words']:
                for run in word['runs']:native_coverage[state,run['status']]+=1
            extra.update(name_layout=report['status'],bar_status=bar['status'])
            if 'columns' in bar:extra['bar_witness_columns']=bar['columns']
            words=baseline['words']
            extra['word_candidates']=words
            expanded=temporal['coverage']
            for word in expanded['words']:
                for run in word['runs']:temporal_runs[state,run['status']]+=1
            extra['temporal_word_candidates']=temporal['words']
            expected_words=expected.split() if state=='target' else []
            aligned=state=='target' and len(words)==len(expected_words)
            for i,word in enumerate(words):
                value=word['candidate']
                outcome=('unaligned' if not aligned else 'abstained' if value is None
                         else 'correct' if value==expected_words[i] else 'wrong')
                word_results[state,outcome]+=1
            for i,word in enumerate(extra['temporal_word_candidates']):
                value=word['candidate']
                outcome=('unaligned' if not aligned else 'abstained' if value is None
                         else 'correct' if value==expected_words[i] else 'wrong')
                temporal_word_results[state,outcome]+=1
        try:
            if native_only:
                value,reason=baseline['actual'],baseline['reason']
                actual=clean_target(value)
                native_reasons[state,reason]+=1
                extra['native_reason']=reason
                expanded_value,expanded_reason=temporal['actual'],temporal['reason']
                expanded_value=clean_target(expanded_value)
                temporal_reasons[state,expanded_reason]+=1
                extra.update(temporal_actual=expanded_value,temporal_reason=expanded_reason)
                if state=='target':
                    expanded_outcome=('target_abstained' if expanded_value is None else
                                      'target_correct' if expanded_value==expected else 'target_wrong')
                else:expanded_outcome=state+('_abstained' if expanded_value is None else '_false_name')
                temporal_counts[expanded_outcome]+=1
            else:actual=clean_target(reader(crop))
        except Exception:
            counts['reader_errors']+=1
            details.append(dict(id=meta['id'],state=state,expected=expected,actual=None,result='reader_error',**extra))
            continue
        if state=='target':
            result='target_abstained' if actual is None else ('target_correct' if actual==expected else 'target_wrong')
        else:
            result=state+('_abstained' if actual is None else '_false_name')
        counts[result]+=1
        details.append(dict(id=meta['id'],state=state,expected=expected,actual=actual,result=result,**extra))
    result=dict(samples=len(samples),counts=dict(counts),details=details,label_binding='sha256' if bound else 'legacy_unbound',
                threshold_inputs=[dict(state=s,status=t,count=n) for (s,t),n in sorted(threshold_counts.items())],
                name_geometry=[dict(state=s,status=t,count=n) for (s,t),n in sorted(geometry_counts.items())])
    if native_only:
        from target_timeline_replay import compare_timeline
        result.update(continuity_comparison={field:compare_timeline(samples,details,field=field)
                      for field in ('actual','temporal_actual','eight_actual','observed_baseline_actual','observed_temporal_actual',
                                    'narrow_baseline_actual','narrow_expanded_actual','narrow_reviewed_actual','narrow_followup_actual')})
        result.update(reader='reviewed_target_native',
            distinct_name_mask_pairs=[dict(state=s,count=len(keys)) for s,keys in sorted(pair_keys.items())],
            isolated_run_coverage=[dict(state=s,status=t,count=n) for (s,t),n in sorted(native_coverage.items())],
            distinct_expected_names=len(names),
            expected_name_counts=dict(sorted(names.items())),
            conflicting_mask_pair_labels=sum(len(v)>1 for v in pair_labels.values()),
            native_reasons=[dict(state=s,status=t,count=n) for (s,t),n in sorted(native_reasons.items())],
            word_outcomes=[dict(state=s,status=t,count=n) for (s,t),n in sorted(word_results.items())],
            temporal_comparison=dict(counts=dict(temporal_counts),
                native_reasons=[dict(state=s,status=t,count=n) for (s,t),n in sorted(temporal_reasons.items())],
                isolated_run_coverage=[dict(state=s,status=t,count=n) for (s,t),n in sorted(temporal_runs.items())],
                word_outcomes=[dict(state=s,status=t,count=n) for (s,t),n in sorted(temporal_word_results.items())],
                scope='Sample71 baseline plus sample72 M/m shapes; same-recording comparison, not independent holdout.'),
            observed_pair_comparison=dict(counts=[dict(mode=m,outcome=o,count=n) for (m,o),n in sorted(observed_counts.items())],
                reasons=[dict(mode=m,state=s,status=t,count=n) for (m,s,t),n in sorted(observed_reasons.items())],scope='Same-capture 8/10px glyph pairs; no cross-height padding or live authority.'),
            narrow_pair_comparison=dict(counts=[dict(mode=m,outcome=o,count=n) for (m,o),n in sorted(narrow_counts.items())],
                reasons=[dict(mode=m,state=s,status=t,count=n) for (m,s,t),n in sorted(narrow_reasons.items())],
                scope='8px narrow-gap exact pair research; reviewed mode includes all 03:05 visible frames; followup additionally includes the 04:21 training pair. Neither is an independent holdout.'),
            eight_pixel_comparison=dict(counts=dict(eight_counts),reasons=[dict(state=s,status=t,count=n) for (s,t),n in sorted(eight_reasons.items())],scope='Offline 8px profile from 0.63.56 frames 262–274; temporal controls only.'),
            eight_bar_geometry=[dict(state=s,status=t,count=n) for (s,t),n in sorted(eight_bar_counts.items())],
            raw_bar_geometry=[dict(state=s,status=t,count=n) for (s,t),n in sorted(raw_bar_counts.items())],
            name_ink_heights=[dict(state=s,heights=list(h),count=n) for (s,h),n in sorted(height_counts.items())],
            presence_controls=[dict(state=s,name_layout=l,raw_bar=t,count=n) for (s,l,t),n in sorted(presence_matrix.items())],
            bar_geometry=[dict(state=s,status=t,count=n) for (s,t),n in sorted(bar_counts.items())],
            scope='Offline exact target glyph comparison; repeated frames are not independent names. Geometry and coverage are not presence, HP or kill authority.')
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence')
    parser.add_argument('labels',help='Independent JSON labels keyed by sample ID')
    parser.add_argument('--bundle',action='store_true',help='Read target evidence embedded in a full diagnostic bundle')
    parser.add_argument('--native-only',action='store_true',help='Run isolated target glyph experiment without OCR')
    args=parser.parse_args()
    from target_labels import read_label_document
    labels=read_label_document(args.labels)
    print(json.dumps(replay(args.evidence,labels,bundle=args.bundle,native_only=args.native_only),indent=2))


if __name__=='__main__':main()
