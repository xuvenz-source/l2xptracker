"""SHA-bound offline target icon witness replay; absence and death are not inferred."""
import argparse,json
from collections import Counter
from target_replay import _bound_samples,_validated_labels
from target_labels import read_label_document
from target_icon_witness import inspect,training_envelopes,RECORDS
from target_tracking import clean_target,name_crop,target_name_mask_details

TRAINING_SHA256='a6d8933f118a3f8a27d7eb86ec4e1452bc6d982fe73330cce4bc114f4d95b6b2'
TRAINING_POSITIVES=frozenset(map(str,range(262,282)))

def native_name(frame,region):
    from target_pairs_06357 import analyze
    masks,reason=target_name_mask_details(name_crop(frame,region))
    return analyze(masks,reason,followup=True)['candidate']

def name_outcome(state,expected,value):
    if state=='target':return 'target_abstained' if value is None else 'target_correct' if value==expected else 'target_wrong'
    return state+('_abstained' if value is None else '_false_name')


def replay(path,document,*,training=False,name_reader=None):
    samples,labels=_bound_samples(path,document,True)
    labels=_validated_labels(labels,samples)
    if training:
        if document['sha256']!=TRAINING_SHA256 or {k for k,(state,_) in labels.items() if state=='target'}!=TRAINING_POSITIVES:
            raise ValueError('Unexpected reviewed training cohort')
        # Verify exactly the reviewed positive cohort, not a new fit to the
        # evaluation frames. Negative labels never alter the stored envelope.
        expected=tuple((r[-2],r[-1]) for r in RECORDS)
        positive=[frame for meta,frame in samples if labels.get(str(meta['id']),(None,None))[0]=='target']
        if training_envelopes(positive)!=expected:
            raise ValueError('Training envelope differs from reviewed constants')
    counts=Counter();reasons=Counter();details=[];baseline=Counter();gated=Counter()
    for meta,frame in samples:
        key=str(meta['id'])
        if key not in labels:
            counts['unlabelled']+=1;continue
        truth,expected=labels[key]
        result=inspect(frame,meta['name']);present=result['state']=='target'
        outcome=(('target_witness' if present else 'target_abstained') if truth=='target'
                 else truth+('_false_witness' if present else '_abstained'))
        counts[outcome]+=1;reasons[result['reason']]+=1
        row=dict(id=meta['id'],expected_state=truth,outcome=outcome,**result)
        if name_reader is not None:
            # Compare exactly the same candidate; labels never choose a name
            # or the eligibility gate. Unknown presence can only withhold it.
            value=clean_target(name_reader(frame,meta['name']))
            accepted=value if present else None
            baseline[name_outcome(truth,expected,value)]+=1
            gated[name_outcome(truth,expected,accepted)]+=1
            row.update(expected_name=expected,ungated_name=value,gated_name=accepted)
        details.append(row)
    report=dict(cohort='training' if training else 'evaluation',counts=dict(counts),reasons=dict(reasons),details=details,
                scope='Offline positive icon witness only. No absence, name, HP, death or reward attribution authority. Distinct retained captures are not independent gameplay sessions.')
    if name_reader is not None:
        from target_timeline_replay import compare_timeline
        from target_interval_audit import compare_intervals
        timeline_rows=[dict(id=r['id'],state=r['expected_state'],expected=r['expected_name'],
                            ungated_name=r['ungated_name'],gated_name=r['gated_name']) for r in details]
        continuity={}
        for mode in ('ungated','gated'):
            timeline=compare_timeline(samples,timeline_rows,field=mode+'_name')
            timeline['interval_comparison']=compare_intervals(timeline['candidate_spans'],timeline['reference_spans'])
            continuity[mode]=timeline
        report['continuity_comparison']=continuity
        report['name_comparison']=dict(ungated=dict(baseline),gated=dict(gated),scope='Same-capture candidate comparison only; no live or kill authority.')
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('bundle');p.add_argument('labels')
    p.add_argument('--training',action='store_true',help='Verify the fixed reviewed training envelope')
    p.add_argument('--native-names',action='store_true',help='Compare staged native name candidates before and after icon gating')
    args=p.parse_args();print(json.dumps(replay(args.bundle,read_label_document(args.labels),training=args.training,
        name_reader=native_name if args.native_names else None),indent=2))
