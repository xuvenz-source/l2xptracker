"""Evaluate the complete offline presence + native-name candidate pipeline."""
import argparse,json
from collections import Counter
from target_evidence import read_evidence,read_bundle_evidence
from target_labels import load_labels,source_identity,train_label
from target_glyph_replay import capture_identity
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
    for meta,frame,label in train:
        state=label['state']
        if state=='unreadable':continue
        if presence.learn(frame,state):train_counts[state]+=1
        if state=='target' and (label['groups'] or label.get('word_groups')):
            if train_label(glyphs,name_crop(frame,meta['name']),label):
                train_counts['glyph_samples']+=1
                if label.get('word_groups'):train_counts['word_glyph_samples']+=1
    recognizer=TargetRecognition(presence,glyphs,first['name'])
    counts=Counter();reasons=Counter();details=[]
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
        details.append(dict(id=meta['id'],expected_state=expected,expected_name=name,
                            outcome=outcome,**result))
    return dict(training=dict(train_counts),evaluation=len(test),counts=dict(counts),
                reasons=dict(reasons),presence=presence.summary(),glyphs=glyphs.summary(),
                details=details,note='Offline candidates only; no live approval or kill attribution.')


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
    with open(a.anchors,encoding='utf-8') as f:anchors=json.load(f)
    print(json.dumps(evaluate(load_labels(train,a.training_labels),load_labels(test,a.evaluation_labels),anchors),indent=2))


if __name__=='__main__':main()
