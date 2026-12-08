"""Offline event-level target association replay with independent labels."""
import json,argparse
from collections import Counter
from target_tracking import TargetTimeline,clean_target
from target_history import session_targets


def replay_attribution(trace):
    """Replay recorded target observations and original reward events.

    Observation rows are in capture order; an explicit interruption is
    represented by {"interrupt": true}. A name of null means unknown.
    Labels map original reward event indices to expected enemy name or
    null (no defensible target association), independently of recognition.
    This is a temporal policy test, not proof of observed enemy deaths.
    """
    timeline=TargetTimeline()
    for row in trace['observations']:
        if row=={'interrupt':True}:
            timeline.interrupt()
            continue
        if not isinstance(row,dict) or set(row)!={'key','captured','name'}:
            raise ValueError('Invalid target observation')
        if type(row['key']) not in (int,str) or isinstance(row['key'],str) and not row['key']:
            raise ValueError('Invalid observation revision')
        if row['name'] is not None and clean_target(row['name']) is None:
            raise ValueError('Invalid observation name')
        timeline.observe(row['key'],row['captured'],row['name'])
    data=dict(events=trace['events'],target_tracking=timeline.archive_data())
    decisions=[]
    session_targets('replay',data,audit=decisions.append)
    labels=trace['labels']
    if not isinstance(labels,dict):raise ValueError('Invalid attribution labels')
    if set(labels)-{str(d['index']) for d in decisions}:
        raise ValueError('Label references excluded or missing reward')
    counts=Counter();details=[]
    for d in decisions:
        key=str(d['index'])
        if key not in labels:
            counts['unlabeled']+=1;continue
        label=labels[key]
        expected=clean_target(label)
        if label is not None and expected is None:raise ValueError('Invalid expected target')
        actual=d['target']
        if expected is None:
            outcome='correct_abstention' if actual is None else 'false_association'
        elif actual is None:outcome='missed_association'
        elif actual.casefold()==expected.casefold():outcome='correct_association'
        else:outcome='wrong_target'
        counts[outcome]+=1
        details.append(dict(d,expected=expected,outcome=outcome))
    return dict(counts=dict(counts),details=details,tracking=timeline.archive_data())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace')
    args=parser.parse_args()
    with open(args.trace,encoding='utf-8') as f:trace=json.load(f)
    print(json.dumps(replay_attribution(trace),indent=2))


if __name__=='__main__':main()
