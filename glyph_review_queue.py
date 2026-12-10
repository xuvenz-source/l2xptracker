"""Profile-isolated, offline exact glyph review ranking; no recognition authority."""
from hashlib import sha256


def run_status(low,high,width,a,b,pairs):
    """Classify an exact packed run, without returning any label."""
    one=a.get(width,{}).get(low,())
    two=b.get(width,{}).get(high,())
    if not one or not two:
        return 'missing_both' if not one and not two else 'missing_low' if not one else 'missing_high'
    common=set(one).intersection(two)
    if not common:return 'threshold_conflict'
    if len(one)!=1 or len(two)!=1:return 'ambiguous_label'
    witnesses=pairs.get(width,{}).get((low,high),())
    if not common.intersection(witnesses):return 'unwitnessed_pair'
    return 'witnessed'


def fingerprint(namespace,height,width,low,high):
    """Domain-separated exact shape identity, preserving target v1 IDs."""
    return sha256(namespace+bytes((height,))+width.to_bytes(2,'big')+low+high).hexdigest()


class ReviewQueue:
    def __init__(self,namespace):
        self.namespace=namespace
        self.entries={}

    def shape_id(self,height,width,low,high):
        return fingerprint(self.namespace,height,width,low,high)

    def record(self,key,status,word_id,sample,example):
        if status=='witnessed':return
        entry=self.entries.get(key)
        if entry is None:
            h,w,_,_=key
            entry=dict(id=self.shape_id(*key),height=h,width=w,status=status,
                       occurrences=0,samples=0,last_sample=None,words=set(),
                       first_example=dict(example))
            self.entries[key]=entry
        entry['occurrences']+=1
        if entry['last_sample']!=sample:
            entry['samples']+=1;entry['last_sample']=sample
        entry['words'].add(word_id)

    def report(self,limit=50):
        entries=sorted(self.entries.values(),key=lambda e:(-len(e['words']),-e['samples'],
                                                          -e['occurrences'],e['id']))
        rows=[]
        for e in entries[:limit]:
            row={k:v for k,v in e.items() if k not in ('words','last_sample')}
            row['first_example']=dict(row['first_example'])
            row['distinct_failed_word_shapes']=len(e['words'])
            rows.append(row)
        return dict(total=len(entries),omitted=max(0,len(entries)-limit),limit=limit,entries=rows,
                    note='Review priority, not expected accuracy gain. Repeated samples and distinct word shapes are not independent captures or verified labels.')
