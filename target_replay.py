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
        from reviewed_target_glyphs import candidate,coverage
        from target_bar_audit import inspect_bar
        reader=lambda crop:candidate(crop)[0]
    counts=Counter();details=[];threshold_counts=Counter();geometry_counts=Counter()
    pair_keys={};native_coverage=Counter();bar_counts=Counter()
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
        if native_only:
            bar=inspect_bar(frame,meta['name'])
            bar_counts[state,bar['status']]+=1
            if masks is not None:
                import numpy as np
                key=tuple((mask.shape,np.packbits(mask).tobytes()) for mask in masks)
                pair_keys.setdefault(state,set()).add(key)
            report=coverage(crop)
            for word in report['words']:
                for run in word['runs']:native_coverage[state,run['status']]+=1
        try:
            actual=clean_target(reader(crop))
        except Exception:
            counts['reader_errors']+=1
            details.append(dict(id=meta['id'],state=state,expected=expected,actual=None,result='reader_error'))
            continue
        if state=='target':
            result='target_abstained' if actual is None else ('target_correct' if actual==expected else 'target_wrong')
        else:
            result=state+('_abstained' if actual is None else '_false_name')
        counts[result]+=1
        details.append(dict(id=meta['id'],state=state,expected=expected,actual=actual,result=result))
    result=dict(samples=len(samples),counts=dict(counts),details=details,label_binding='sha256' if bound else 'legacy_unbound',
                threshold_inputs=[dict(state=s,status=t,count=n) for (s,t),n in sorted(threshold_counts.items())],
                name_geometry=[dict(state=s,status=t,count=n) for (s,t),n in sorted(geometry_counts.items())])
    if native_only:
        result.update(reader='reviewed_target_native',
            distinct_name_mask_pairs=[dict(state=s,count=len(keys)) for s,keys in sorted(pair_keys.items())],
            isolated_run_coverage=[dict(state=s,status=t,count=n) for (s,t),n in sorted(native_coverage.items())],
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
    with open(args.labels,encoding='utf-8') as f:labels=json.load(f)
    print(json.dumps(replay(args.evidence,labels,bundle=args.bundle,native_only=args.native_only),indent=2))


if __name__=='__main__':main()
