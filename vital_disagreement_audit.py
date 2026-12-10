"""Offline numeric-versus-colour vital disagreement analysis.

Independent human labels are optional; correlated colour thresholds and
OCR votes are never counted as independent ground truth.
"""
from math import isfinite
from vitals import fill_colour_evidence,parse_pair

def _valid_pair(pair):
    return (isinstance(pair,(tuple,list)) and len(pair)==2 and
            all(type(v) is int for v in pair) and 0<=pair[0]<=pair[1]<=9999999 and pair[1]>0)

def compare_report(report,readings=(),*,expected=None,tolerance=.04):
    if type(tolerance) not in (float,int) or not isfinite(tolerance) or not 0<=tolerance<=1:
        raise ValueError('Invalid comparison tolerance')
    if expected is not None and not _valid_pair(expected):
        raise ValueError('Invalid independently reviewed pair')
    if report is None:return dict(status='unavailable',comparisons=[])
    votes={}
    invalid=0
    for reading in readings:
        pair=parse_pair(reading) if isinstance(reading,str) else None
        if pair is None:invalid+=1
        else:votes[pair]=votes.get(pair,0)+1
    observed=sorted(votes)
    status=('no_numeric_vote' if not observed else 'numeric_conflict' if len(observed)>1
            else 'numeric_consensus' if votes[observed[0]]>=2 else 'single_numeric_vote')
    reference=tuple(expected) if expected is not None else None
    candidates=[(p['profile'],p.get('candidate_fraction'),p.get('geometry_reason')) for p in report['profiles']]
    for key in ('anchored_band_comparison','paired_endpoint_comparison'):
        p=report.get(key)
        if p is not None:candidates.append((key,p.get('candidate_fraction'),p.get('geometry_reason')))
    results=[]
    for name,value,reason in candidates:
        valid=type(value) in (float,int) and isfinite(value) and 0<=value<=1
        errors=[dict(pair=list(pair),votes=votes[pair],difference=value-pair[0]/pair[1],
                     within_tolerance=abs(value-pair[0]/pair[1])<=tolerance) for pair in observed] if valid else []
        delta=value-reference[0]/reference[1] if valid and reference is not None else None
        results.append(dict(profile=name,fraction=value if valid else None,geometry_reason=reason,
                            numeric_comparisons=errors,reviewed_difference=delta,
                            reviewed_agreement=None if delta is None else abs(delta)<=tolerance))
    return dict(status=status,invalid_votes=invalid,distinct_numeric_pairs=len(observed),
                expected=list(reference) if reference is not None else None,
                comparisons=results,scope='Comparison only; no corrected value or live authority.')

def inspect_vital(bar,kind,readings=(),*,expected=None):
    return compare_report(fill_colour_evidence(bar,kind,include_dark_control=True),
                          readings,expected=expected)
