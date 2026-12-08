"""Train/evaluate isolated target glyphs from independently labelled evidence."""
import argparse,hashlib,json
from collections import Counter
from target_evidence import read_evidence,read_bundle_evidence
from target_labels import load_labels,source_identity
from target_glyphs import TargetGlyphProfile
from target_tracking import name_crop,clean_target


def crop_identity(crop):
    return (crop.shape,hashlib.sha256(crop.tobytes()).digest())


def capture_identity(meta):
    # Same capture may be exported into multiple ZIPs under a new ID.
    return (meta['captured'],meta['sha256'])


def evaluate(training,evaluation):
    """Inputs are independently validated (metadata, frame, label) triples.

    Reject shared captures, even when IDs differ; report exact name-crop
    overlap separately. Distinct source files do not prove distinct
    gameplay sessions, so reviewers must choose disjoint sessions.
    """
    train=list(training);test=list(evaluation)
    captures=[capture_identity(m) for m,_,_ in train+test]
    if len(set(captures))!=len(captures):
        raise ValueError('Repeated capture in training/evaluation partitions')
    profile=TargetGlyphProfile();trained=0;train_pixels=set()
    for meta,frame,label in train:
        if label['state']!='target' or not label['groups']:continue
        crop=name_crop(frame,meta['name'])
        if profile.learn(crop,label['name'],label['groups']):
            trained+=1;train_pixels.add(crop_identity(crop))
    counts=Counter();unseen=Counter();details=[]
    for meta,frame,label in test:
        crop=name_crop(frame,meta['name'])
        overlap=crop_identity(crop) in train_pixels
        actual,reason=profile.read_details(crop)
        state=label['state'];expected=label['name']
        if state=='target':
            result='target_abstained' if actual is None else ('target_correct' if actual==expected else 'target_wrong')
        else:result=state+('_abstained' if actual is None else '_false_name')
        counts[result]+=1
        if not overlap:unseen[result]+=1
        details.append(dict(id=meta['id'],state=state,expected=expected,actual=actual,
                            reason=reason,result=result,seen_name_pixels=overlap))
    return dict(training_labels=len(train),trained_samples=trained,evaluation_labels=len(test),
                exact_name_crop_overlap=sum(d['seen_name_pixels'] for d in details),
                counts=dict(counts),unseen_name_crop_counts=dict(unseen),
                profile=profile.summary(),details=details)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('training_evidence');p.add_argument('training_labels')
    p.add_argument('evaluation_evidence');p.add_argument('evaluation_labels')
    p.add_argument('--training-bundle',action='store_true')
    p.add_argument('--evaluation-bundle',action='store_true')
    a=p.parse_args()
    train=(read_bundle_evidence if a.training_bundle else read_evidence)(a.training_evidence)
    test=(read_bundle_evidence if a.evaluation_bundle else read_evidence)(a.evaluation_evidence)
    if source_identity(train)==source_identity(test):
        raise ValueError('Select different evidence recordings for training and evaluation')
    print(json.dumps(evaluate(load_labels(train,a.training_labels),load_labels(test,a.evaluation_labels)),indent=2))


if __name__=='__main__':main()
