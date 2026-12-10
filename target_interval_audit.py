"""Offline exact duration comparison of confirmed target intervals.

Zero-length confirmations count as observations but contribute no time.
Intervals are never extrapolated beyond their recorded endpoints.
"""
from target_tracking import stamp,validate_spans


def _microseconds(start,end):
    delta=end-start
    return (delta.days*86400+delta.seconds)*1000000+delta.microseconds


def compare_intervals(candidate,reference):
    """Linear sweep over two independently validated, disjoint timelines."""
    def parsed(rows):
        return [(stamp(r['start']),stamp(r['end']),r['name'].casefold())
                for r in validate_spans(rows)]
    a,b=parsed(candidate),parsed(reference)
    actual=sum(_microseconds(s,e) for s,e,_ in a)
    expected=sum(_microseconds(s,e) for s,e,_ in b)
    correct=wrong=0;i=j=0
    while i<len(a) and j<len(b):
        s,e,n=a[i];u,v,m=b[j]
        start=max(s,u);end=min(e,v)
        if start<end:
            duration=_microseconds(start,end)
            if n==m:correct+=duration
            else:wrong+=duration
        if e<=v:i+=1
        if v<=e:j+=1
    return dict(candidate_intervals=len(a),reference_intervals=len(b),
                candidate_us=actual,reference_us=expected,matching_us=correct,
                conflicting_us=wrong,candidate_only_us=actual-correct-wrong,
                reference_only_us=expected-correct-wrong,
                scope='Confirmed interval duration only; no inferred deaths, rewards or unobserved time.')
