"""Evaluate the complete offline presence + native-name candidate pipeline."""
import argparse,json
from collections import Counter
from target_evidence import read_evidence,read_bundle_evidence
from target_labels import load_labels,source_identity,train_label
from target_glyph_replay import capture_identity,crop_identity,paired_ink_identity
from diagnostic_json import strict_loads
from target_presence import TargetPresenceProfile
from target_glyphs import TargetGlyphProfile
from target_recognition import TargetRecognition
from target_tracking import name_crop


def evaluate(training,evaluation,anchors):
    train=list(training);test=list(evaluation)
    if not train or not test:raise ValueError('Both reviewed partitions are required')
    captures=[capture_identity(m) for m,_,_ in train+test]
    if len(set(captures))!=len(captures):raise ValueError('Repeated capture across partitions')
    first=train[0][0]
    geometry=(first['width'],first['height'],first['name'])
    if any((m['width'],m['height'],m['name'])!=geometry for m,_,_ in train+test):
        raise ValueError('Pipeline replay requires one consistent frame/name geometry')
    presence=TargetPresenceProfile(*geometry,anchors)
    glyphs=TargetGlyphProfile()
    train_counts=Counter()
    training_frames={crop_identity(frame) for _,frame,_ in train}
    training_crops={crop_identity(name_crop(frame,meta['name'])) for meta,frame,_ in train}
    glyph_crops=set();glyph_ink=set()
    for meta,frame,label in train:
        state=label['state']
        if state=='unreadable':continue
        if presence.learn(frame,state):train_counts[state]+=1
        if state=='target' and (label['groups'] or label.get('word_groups')):
            crop=name_crop(frame,meta['name'])
            if train_label(glyphs,crop,label):
                glyph_crops.add(crop_identity(crop))
                ink=paired_ink_identity(crop)
                if ink is not None:glyph_ink.add(ink)
                train_counts['glyph_samples']+=1
                if label.get('word_groups'):train_counts['word_glyph_samples']+=1
    recognizer=TargetRecognition(presence,glyphs,first['name'])
    counts=Counter();reasons=Counter();details=[]
    unseen_frames=Counter();unseen_crops=Counter();unseen_glyph_crops=Counter()
    unseen_signatures=Counter();unseen_ink=Counter()
    for meta,frame,label in test:
        result=recognizer.recognize(frame)
        expected=label['state'];name=label['name']
        if expected=='target':
            if result['name'] is not None:outcome='target_correct' if result['name']==name else 'target_wrong'
            elif result['state']=='no_target':outcome='target_false_absence'
            else:outcome='target_abstained'
        elif expected=='no_target':
            if result['name'] is not None:outcome='no_target_false_name'
            elif result['state']=='target':outcome='no_target_false_presence'
            elif result['state']=='no_target':outcome='no_target_correct'
            else:outcome='no_target_abstained'
        else:
            outcome='unreadable_abstained' if result['state']=='unknown' else 'unreadable_classified'
        counts[outcome]+=1;reasons[result['reason']]+=1
        frame_seen=crop_identity(frame) in training_frames
        crop=name_crop(frame,meta['name'])
        crop_key=crop_identity(crop)
        ink=paired_ink_identity(crop)
        ink_seen=None if ink is None else ink in glyph_ink
        crop_seen=crop_key in training_crops
        glyph_seen=crop_key in glyph_crops
        signature_seen=presence.signature(frame) in presence.signatures
        for seen,subset in ((frame_seen,unseen_frames),(crop_seen,unseen_crops),
                            (glyph_seen,unseen_glyph_crops),(signature_seen,unseen_signatures)):
            if not seen:subset[outcome]+=1
        if ink_seen is False:unseen_ink[outcome]+=1
        details.append(dict(id=meta['id'],expected_state=expected,expected_name=name,
                            outcome=outcome,seen_frame_pixels=frame_seen,
                            seen_name_pixels=crop_seen,seen_trained_glyph_pixels=glyph_seen,
                            seen_presence_signature=signature_seen,seen_trained_paired_ink=ink_seen,**result))
    return dict(training=dict(train_counts),evaluation=len(test),counts=dict(counts),
                reasons=dict(reasons),presence=presence.summary(),glyphs=glyphs.summary(),
                overlap=dict(exact_frame=sum(d['seen_frame_pixels'] for d in details),
                             exact_name_crop=sum(d['seen_name_pixels'] for d in details),
                             trained_glyph_crop=sum(d['seen_trained_glyph_pixels'] for d in details),
                             presence_signature=sum(d['seen_presence_signature'] for d in details)),
                trained_paired_ink_overlap=sum(d['seen_trained_paired_ink'] is True for d in details),
                paired_ink_unavailable=sum(d['seen_trained_paired_ink'] is None for d in details),
                unseen_trained_paired_ink_counts=dict(unseen_ink),
                unseen_frame_counts=dict(unseen_frames),unseen_name_crop_counts=dict(unseen_crops),
                unseen_trained_glyph_crop_counts=dict(unseen_glyph_crops),
                unseen_presence_signature_counts=dict(unseen_signatures),
                details=details,note='Offline candidates only; no live approval or kill attribution. Distinct captures or pixels do not establish independent gameplay sessions; exact anchor reuse is required by this baseline.')


def load_anchors(path):
    """Bound the actual read; reject ambiguous rectangle keys before training."""
    limit=16*1024
    with open(path,'rb') as source:raw=source.read(limit+1)
    if not 0<len(raw)<=limit:raise ValueError('Unsupported presence anchor file size')
    return strict_loads(raw.decode('utf-8'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('training_evidence');p.add_argument('training_labels')
    p.add_argument('evaluation_evidence');p.add_argument('evaluation_labels')
    p.add_argument('anchors',help='JSON list of two independently selected frame-relative rectangles')
    p.add_argument('--training-bundle',action='store_true')
    p.add_argument('--evaluation-bundle',action='store_true')
    a=p.parse_args()
    train=(read_bundle_evidence if a.training_bundle else read_evidence)(a.training_evidence)
    test=(read_bundle_evidence if a.evaluation_bundle else read_evidence)(a.evaluation_evidence)
    if source_identity(train)==source_identity(test):raise ValueError('Use separate recordings')
    anchors=load_anchors(a.anchors)
    print(json.dumps(evaluate(load_labels(train,a.training_labels),load_labels(test,a.evaluation_labels),anchors),indent=2))


if __name__=='__main__':main()
