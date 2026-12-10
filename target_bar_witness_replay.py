"""Bound offline bar witness and adjacent same-name visual transition replay."""
import argparse,json
from collections import Counter
from target_replay import _bound_samples,_validated_labels
from target_labels import read_label_document
from target_icon_replay import TRAINING_SHA256,TRAINING_POSITIVES
from target_bar_witness import inspect_track,training_bounds,FILLED_LOW,FILLED_HIGH,EMPTY_LOW,EMPTY_HIGH
from target_frame_candidate import frame_candidate
from target_tracking import clean_target,stamp,MAX_GAP_SECONDS


def transitions(rows):
    """Adjacent, same-name, fully witnessed tracks only. Never infer kills."""
    counts=Counter();changes=[];previous=None
    for row in rows:
        time=stamp(row['captured']);name=clean_target(row['name'])
        columns=row['columns'];geometry=row['geometry'];ident=row['id']
        if name is None or type(columns) is not int or not 0<=columns<=150:
            previous=None;counts['unavailable']+=1;continue
        if previous is not None:
            last_id,last_time,last_geometry,last_name,last_columns=previous
            if ident!=last_id+1 or not 0<(time-last_time).total_seconds()<=MAX_GAP_SECONDS or geometry!=last_geometry or name.casefold()!=last_name.casefold():
                counts['discontinuity']+=1
            else:
                change=('unchanged' if columns==last_columns else 'red_to_empty' if columns==0 else
                        'empty_to_red' if last_columns==0 else 'increase' if columns>last_columns else 'decrease')
                counts[change]+=1
                changes.append(dict(previous_id=last_id,id=ident,name=name,before=last_columns,after=columns,change=change,
                                    previous_captured=last_time.isoformat(timespec='microseconds'),
                                    captured=time.isoformat(timespec='microseconds')))
        previous=(ident,time,geometry,name,columns)
    return dict(counts=dict(counts),changes=changes,scope='Adjacent same-name rendered bar changes only; not same enemy identity, HP or death proof.')


def replay(path,document,*,training=False):
    samples,raw=_bound_samples(path,document,True);labels=_validated_labels(raw,samples)
    if training:
        if document['sha256']!=TRAINING_SHA256 or {k for k,(state,_) in labels.items() if state=='target'}!=TRAINING_POSITIVES:
            raise ValueError('Unexpected reviewed training cohort')
        positives=[(frame,meta['name']) for meta,frame in samples if str(meta['id']) in TRAINING_POSITIVES]
        if training_bounds(positives)!=(FILLED_LOW,FILLED_HIGH,EMPTY_LOW,EMPTY_HIGH):
            raise ValueError('Training palette differs from reviewed constants')
    counts=Counter();details=[];sequence=[]
    for meta,frame in samples:
        label=labels.get(str(meta['id']))
        bar=inspect_track(frame,meta['name']) if label else dict(status='unknown',reason='unlabelled',columns=None,prefix_columns=None)
        name=frame_candidate(frame,meta['name'])['name'] if label and bar['columns'] is not None else None
        geometry=(meta['width'],meta['height'],tuple(sorted(meta['name'].items())))
        sequence.append(dict(id=meta['id'],captured=meta['captured'],geometry=geometry,name=name,columns=bar['columns']))
        if label is None:counts['unlabelled']+=1;continue
        state,expected=label
        counts[state+'_'+bar['status']]+=1
        details.append(dict(id=meta['id'],expected_state=state,expected_name=expected,name=name,**bar))
    return dict(cohort='training' if training else 'evaluation',counts=dict(counts),details=details,
                transitions=transitions(sequence),scope='Offline visual bar witnesses only; no numeric HP, presence absence, kill or reward authority.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('bundle');p.add_argument('labels');p.add_argument('--training',action='store_true')
    args=p.parse_args();print(json.dumps(replay(args.bundle,read_label_document(args.labels),training=args.training),indent=2))
