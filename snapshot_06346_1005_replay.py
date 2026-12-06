"""Targeted 10:05 snapshot regression, not a live accuracy benchmark."""
from snapshot_06346_1005_data import xp_cases,loot_cases


def distinct_loot():
    seen={}
    for n,p,label,lo,hi in loot_cases():
        key=(p,lo.shape,lo.tobytes(),hi.tobytes())
        if key in seen:
            if seen[key][2]!=label:raise ValueError('Conflicting duplicate loot reference')
            continue
        seen[key]=(n,p,label,lo,hi)
    return list(seen.values())


def xp_token_audit(row,threshold,index):
    from chat_native import colour_mask,parts,signature
    mask=colour_mask(row,'xp',threshold)
    spans=parts(mask,5)
    if len(spans)!=8:return None
    words=[]
    for i,(a,b) in enumerate(spans):
        word=mask[:,a:b]
        fields=[word[:,l:r] for l,r in parts(word,1)] if i in (3,6) else [word]
        for field in fields:
            sig=signature(field)
            labels=tuple(sorted(label for label,variants in index.items() if sig in variants))
            words.append(dict(position=i,signature=sig,labels=labels))
    return words


def run_replay():
    from unittest.mock import patch
    from small_reward import merge_small_library,XP_SMALL_GLYPHS,small_xp_library,recognise
    import xp_exact17 as exact
    from snapshot_06345_1621_loot_replay import run_snapshot_loot
    def read(row):
        return recognise(row,'xp') or exact.recognise_padded(row)
    def clear():
        exact.digits.cache_clear();exact.word_labels.cache_clear()
    rows=[]
    for n,row in xp_cases():
        clear()
        with patch('small_reward.small_xp_library',side_effect=lambda t:merge_small_library('xp',t,XP_SMALL_GLYPHS)),patch('xp_exact17.small_xp_library',side_effect=lambda t:merge_small_library('xp',t,XP_SMALL_GLYPHS)):
            before=read(row)
        clear()
        try:
            after=read(row)
            audit={str(t):xp_token_audit(row,t,small_xp_library(t)) for t in (235,245)}
            rows.append(dict(row=n,expected=(237,9),baseline=before,updated=after,tokens=audit))
        finally:clear()
    return dict(scope=__doc__.strip(),xp=rows,loot_source_rows=len(list(loot_cases())),
                loot=run_snapshot_loot(distinct_loot()))


if __name__=='__main__':
    import json
    print(json.dumps(run_replay(),indent=2))
