"""Offline exact-anchor presence baseline, not a validated game classifier.

A reviewer supplies two nonoverlapping native frame-relative anchor areas
outside the changing name field. Only independently labeled frames can
teach the profile. Unseen or conflicting signatures always abstain.
"""
import hashlib
from collections import Counter
import numpy as np
from target_calibration import FIELDS
from target_tracking import name_crop

MAX_SIGNATURES=128
STATES=('target','no_target')


def _rect(r,w,h):
    if not isinstance(r,dict) or set(r)!=set(FIELDS):
        raise ValueError('Invalid presence anchor rectangle')
    x,y,a,b=(r[k] for k in FIELDS)
    if (any(type(v) is not int for v in (x,y,a,b)) or min(x,y)<0
            or not 2<=a<=128 or not 2<=b<=64 or x+a>w or y+b>h):
        raise ValueError('Presence anchor outside native frame')
    return x,y,a,b


def _overlap(a,b):
    x,y,w,h=a;X,Y,W,H=b
    return x<X+W and X<x+w and y<Y+H and Y<y+h


class TargetPresenceProfile:
    def __init__(self,width,height,name,anchors):
        if (type(width) is not int or type(height) is not int
                or not 12<=width<=1024 or not 7<=height<=256):
            raise ValueError('Invalid presence frame size')
        self.shape=(height,width,3)
        if not isinstance(name,dict) or set(name)!=set(FIELDS):
            raise ValueError('Invalid presence name area')
        probe=np.zeros(self.shape,np.uint8)
        if name_crop(probe,name) is None:raise ValueError('Invalid presence name area')
        n=tuple(name[k] for k in FIELDS)
        if not isinstance(anchors,(list,tuple)) or len(anchors)!=2:
            raise ValueError('Exactly two anchors required')
        self.anchors=tuple(_rect(r,width,height) for r in anchors)
        if _overlap(*self.anchors) or any(_overlap(r,n) for r in self.anchors):
            raise ValueError('Presence anchors must not overlap each other or name')
        self.signatures={}
        self.saturated=False

    def signature(self,frame):
        if not isinstance(frame,np.ndarray) or frame.dtype!=np.uint8 or frame.shape!=self.shape:
            return None
        result=[]
        for x,y,w,h in self.anchors:
            crop=frame[y:y+h,x:x+w]
            result.append(hashlib.sha256(crop.tobytes()).digest())
        return tuple(result)

    def learn(self,frame,state):
        if state not in STATES:raise ValueError('Independent target or no-target label required')
        sig=self.signature(frame)
        if sig is None:raise ValueError('Presence frame does not match profile')
        if sig not in self.signatures:
            if len(self.signatures)>=MAX_SIGNATURES:
                # An omitted contradictory example could invalidate prior
                # recognition. Fail the entire profile closed on saturation.
                self.saturated=True
                return False
            self.signatures[sig]=set()
        self.signatures[sig].add(state)
        return True

    def classify(self,frame):
        if self.saturated:return 'unknown'
        sig=self.signature(frame)
        if sig is None:return 'unknown'
        labels=self.signatures.get(sig,set())
        return next(iter(labels)) if len(labels)==1 else 'unknown'

    def summary(self):
        return dict(signatures=len(self.signatures),
                    conflicts=sum(len(s)>1 for s in self.signatures.values()),
                    saturated=self.saturated)


def replay_presence(profile,training,evaluation):
    """Distinct evidence identities are required across the two partitions.

    Each row is (source-qualified id, native frame, independent state).
    This is an offline baseline; matching pixels across recordings can
    still be correlated, so session-disjoint real evaluation is required.
    """
    train=list(training);test=list(evaluation)
    ids=[r[0] for r in train+test]
    if len(set(ids))!=len(ids):raise ValueError('Overlapping or repeated presence sample IDs')
    if profile.signatures or profile.saturated:raise ValueError('Replay needs a fresh profile')
    for _,frame,state in train:
        profile.learn(frame,state)
    counts=Counter();details=[]
    for key,frame,expected in test:
        if expected not in (*STATES,'unreadable'):
            raise ValueError('Invalid independent evaluation label')
        actual=profile.classify(frame)
        if actual=='unknown':outcome=expected+'_abstained'
        elif expected=='unreadable':outcome='unreadable_false_classification'
        elif actual==expected:outcome=expected+'_correct'
        else:outcome=expected+'_wrong'
        counts[outcome]+=1
        details.append(dict(id=key,expected=expected,actual=actual,outcome=outcome))
    return dict(training=len(train),evaluation=len(test),counts=dict(counts),
                profile=profile.summary(),details=details)
