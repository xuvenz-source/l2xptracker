"""Existing physical-row overlap algorithm shared by live and shadow capture."""
import numpy as np


def overlap(old,new):
    # Compare the physical rows, not global text hashes. Repeated lines count
    # independently when their movement can be observed.
    n=len(old); scores=[]
    if n != len(new) or n<3: return None
    # Row populations do not depend on the candidate displacement.
    binary=old.dtype==np.bool_ and new.dtype==np.bool_
    old_counts=old.sum(axis=(1,2))
    # Exact stationary frames with at least two active rows already meet
    # the original zero-shift Dice and tie rules with score 1. Sparse
    # stationary frames must still go through the full overlap search.
    if binary and (old_counts>12).sum()>=2 and np.array_equal(old,new):return 0
    new_counts=new.sum(axis=(1,2))
    for shift in range(n-1):
        ca=old_counts[shift:];cb=new_counts[:n-shift]
        total=ca+cb;active=total>24
        if active.sum()<2:continue
        denominator=total[active]
        if binary:
            # Even perfect spatial alignment cannot share more pixels
            # than the smaller row population. Reject impossible shifts
            # before allocating/intersecting any full row masks.
            upper=2*np.minimum(ca[active],cb[active])/denominator
            if upper.mean()<.68 or (upper>=.55).mean()<.75:continue
        shared=(old[shift:]&new[:n-shift]).sum(axis=(1,2))
        dice=2*shared[active]/denominator
        score=float(np.mean(dice))
        if score>=.68 and (dice>=.55).mean()>=.75:
            # A valid zero shift within .07 of the theoretical maximum
            # must win the existing smallest-shift tie rule. No later
            # candidate can change that decision.
            if shift==0 and score>=1-.07:return 0
            scores.append((shift,score))
    if not scores: return None
    best=max(s for _,s in scores)
    return min(k for k,s in scores if s>=best-.07)
