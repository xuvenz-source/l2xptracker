"""Independent labels and conservative target-name replay metrics."""
import argparse,json
from collections import Counter
from target_evidence import read_evidence,read_bundle_evidence
from target_tracking import clean_target,name_crop,read_target_name


def replay(path,labels,reader=read_target_name,*,bundle=False):
    """Labels: {sample_id: {'state': 'target|no_target|unreadable', 'name': ...}}.

    Unlabeled frames are reported separately; abstention is not a correct
    name read. A no-target label measures false name acceptance, not proof
    that the current reader has an absence classifier.
    """
    samples=read_bundle_evidence(path) if bundle else read_evidence(path)
    if not isinstance(labels,dict):raise ValueError('Invalid target labels')
    ids={str(m['id']) for m,_ in samples}
    if set(labels)-ids:raise ValueError('Unknown target evidence label ID')
    counts=Counter();details=[]
    for meta,frame in samples:
        key=str(meta['id'])
        if key not in labels:
            counts['unlabeled']+=1;continue
        label=labels[key]
        if not isinstance(label,dict) or label.get('state') not in ('target','no_target','unreadable'):
            raise ValueError('Invalid target evidence label')
        state=label['state'];expected=None
        if state=='target':
            expected=clean_target(label.get('name'))
            if expected is None:raise ValueError('Target label requires a valid name')
        elif label.get('name') is not None:raise ValueError('Non-target labels cannot have a name')
        try:
            actual=clean_target(reader(name_crop(frame,meta['name'])))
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
    return dict(samples=len(samples),counts=dict(counts),details=details)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence')
    parser.add_argument('labels',help='Independent JSON labels keyed by sample ID')
    parser.add_argument('--bundle',action='store_true',help='Read target evidence embedded in a full diagnostic bundle')
    args=parser.parse_args()
    with open(args.labels,encoding='utf-8') as f:labels=json.load(f)
    print(json.dumps(replay(args.evidence,labels,bundle=args.bundle),indent=2))


if __name__=='__main__':main()
