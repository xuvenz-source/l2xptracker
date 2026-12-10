"""SHA-bound offline target icon witness replay; absence and death are not inferred."""
import argparse,json
from collections import Counter
from target_replay import _bound_samples,_validated_labels
from target_labels import read_label_document
from target_icon_witness import inspect,training_envelopes,RECORDS


def replay(path,document,*,training=False):
    samples,labels=_bound_samples(path,document,True)
    labels=_validated_labels(labels,samples)
    if training:
        # Verify exactly the reviewed positive cohort, not a new fit to the
        # evaluation frames. Negative labels never alter the stored envelope.
        expected=tuple((r[-2],r[-1]) for r in RECORDS)
        positive=[frame for meta,frame in samples if labels.get(str(meta['id']),(None,None))[0]=='target']
        if training_envelopes(positive)!=expected:
            raise ValueError('Training envelope differs from reviewed constants')
    counts=Counter();reasons=Counter();details=[]
    for meta,frame in samples:
        key=str(meta['id'])
        if key not in labels:
            counts['unlabelled']+=1;continue
        truth,_=labels[key]
        result=inspect(frame,meta['name']);present=result['state']=='target'
        outcome=(('target_witness' if present else 'target_abstained') if truth=='target'
                 else truth+('_false_witness' if present else '_abstained'))
        counts[outcome]+=1;reasons[result['reason']]+=1
        details.append(dict(id=meta['id'],expected_state=truth,outcome=outcome,**result))
    return dict(cohort='training' if training else 'evaluation',counts=dict(counts),reasons=dict(reasons),details=details,
                scope='Offline positive icon witness only. No absence, name, HP, death or reward attribution authority. Distinct retained captures are not independent gameplay sessions.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('bundle');p.add_argument('labels')
    p.add_argument('--training',action='store_true',help='Verify the fixed reviewed training envelope')
    args=p.parse_args();print(json.dumps(replay(args.bundle,read_label_document(args.labels),training=args.training),indent=2))
