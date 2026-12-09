"""Train/evaluate isolated target glyphs from independently labelled evidence."""
import argparse,hashlib,json,time
from collections import Counter
from target_evidence import read_evidence,read_bundle_evidence
from target_labels import load_labels,source_identity,train_label
from target_glyphs import TargetGlyphProfile,prepared_name
from target_tracking import name_crop,clean_target


def crop_identity(crop):
    return (crop.shape,hashlib.sha256(crop.tobytes()).digest())


def paired_ink_identity(crop):
    """Exact normalized threshold pair, excluding RGB/background and offset.

    An unavailable geometry is not a novel mask or a matching mask.
    This identity is for overlap reporting only, never glyph training.
    """
    prepared=prepared_name(crop)
    if prepared is None:return None
    low,high,_=prepared
    return (crop_identity(low),crop_identity(high))


def capture_identity(meta):
    # Same capture may be exported into multiple ZIPs under a new ID.
    return (meta['captured'],meta['sha256'])


def evaluate(training,evaluation,*,reference=None):
    """Inputs are independently validated (metadata, frame, label) triples.

    Reject shared captures, even when IDs differ; report exact name-crop
    overlap separately. Distinct source files do not prove distinct
    gameplay sessions, so reviewers must choose disjoint sessions.
    """
    train=list(training);test=list(evaluation)
    captures=[capture_identity(m) for m,_,_ in train+test]
    if len(set(captures))!=len(captures):
        raise ValueError('Repeated capture in training/evaluation partitions')
    profile=TargetGlyphProfile();trained=0;word_trained=0;train_pixels=set();train_ink=set()
    for meta,frame,label in train:
        if label['state']!='target' or not (label['groups'] or label.get('word_groups')):continue
        crop=name_crop(frame,meta['name'])
        if train_label(profile,crop,label):
            trained+=1;train_pixels.add(crop_identity(crop))
            ink=paired_ink_identity(crop)
            if ink is not None:train_ink.add(ink)
            word_trained+=bool(label.get('word_groups'))
    counts=Counter();unseen=Counter();unseen_ink=Counter();details=[]
    native_seconds=0.0;reference_seconds=0.0;reference_counts=Counter();agreements=Counter()
    for meta,frame,label in test:
        crop=name_crop(frame,meta['name'])
        overlap=crop_identity(crop) in train_pixels
        ink=paired_ink_identity(crop)
        ink_seen=None if ink is None else ink in train_ink
        started=time.perf_counter()
        actual,reason=profile.read_details(crop)
        native_seconds+=time.perf_counter()-started
        state=label['state'];expected=label['name']
        if state=='target':
            result='target_abstained' if actual is None else ('target_correct' if actual==expected else 'target_wrong')
        else:result=state+('_abstained' if actual is None else '_false_name')
        counts[result]+=1
        if not overlap:unseen[result]+=1
        if ink_seen is False:unseen_ink[result]+=1
        detail=dict(id=meta['id'],state=state,expected=expected,actual=actual,
                    reason=reason,result=result,seen_name_pixels=overlap,seen_paired_ink=ink_seen)
        if reference is not None:
            started=time.perf_counter()
            try:other=clean_target(reference(crop));error=False
            except Exception:other=None;error=True
            reference_seconds+=time.perf_counter()-started
            if error:ref_result='reader_error'
            elif state=='target':ref_result='target_abstained' if other is None else ('target_correct' if other==expected else 'target_wrong')
            else:ref_result=state+('_abstained' if other is None else '_false_name')
            reference_counts[ref_result]+=1
            agreement=('reference_error' if error else 'both_abstained' if actual is None and other is None
                       else 'native_only' if other is None else 'reference_only' if actual is None
                       else 'same_name' if actual==other else 'disagree')
            agreements[agreement]+=1
            detail.update(reference_actual=other,reference_result=ref_result,agreement=agreement)
        details.append(detail)
    report=dict(training_labels=len(train),trained_samples=trained,word_trained_samples=word_trained,evaluation_labels=len(test),
                exact_name_crop_overlap=sum(d['seen_name_pixels'] for d in details),
                counts=dict(counts),unseen_name_crop_counts=dict(unseen),
                exact_paired_ink_overlap=sum(d['seen_paired_ink'] is True for d in details),
                paired_ink_unavailable=sum(d['seen_paired_ink'] is None for d in details),
                unseen_paired_ink_counts=dict(unseen_ink),
                profile=profile.summary(),native_cache=profile.cache_summary(),details=details)
    if reference is not None:
        report['comparison']=dict(reference_counts=dict(reference_counts),agreement=dict(agreements),
                                  native_seconds=native_seconds,reference_seconds=reference_seconds,
                                  note='Offline elapsed time, including preprocessing/cache; not live CPU cost.')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('training_evidence');p.add_argument('training_labels')
    p.add_argument('evaluation_evidence');p.add_argument('evaluation_labels')
    p.add_argument('--training-bundle',action='store_true')
    p.add_argument('--evaluation-bundle',action='store_true')
    p.add_argument('--compare-ocr',action='store_true',help='Run provisional Tesseract reader separately on the same holdout')
    a=p.parse_args()
    train=(read_bundle_evidence if a.training_bundle else read_evidence)(a.training_evidence)
    test=(read_bundle_evidence if a.evaluation_bundle else read_evidence)(a.evaluation_evidence)
    if source_identity(train)==source_identity(test):
        raise ValueError('Select different evidence recordings for training and evaluation')
    reference=None
    if a.compare_ocr:
        from target_tracking import read_target_name
        reference=read_target_name
    print(json.dumps(evaluate(load_labels(train,a.training_labels),load_labels(test,a.evaluation_labels),reference=reference),indent=2))


if __name__=='__main__':main()
