"""Final-bundle offline comparison, separate from both live readers and training."""
import base64,zlib
import numpy as np
from snapshot_06345_1621_loot_replay import cases,run_snapshot_loot
from bundle_06345_1633_data import records,ADENA58
from bundle_06344_1339_replay import reward_row
from historical_glyph_batch2 import classify
import paired_glyphs as paired
import paired_reward_glyphs as strict
import expanded_reward_shadow as shadow

def loot_cases():
    return cases(records())

def adena_masks():
    h,w=9,153
    size=(h*w+7)//8
    raw=zlib.decompress(base64.b64decode(ADENA58,validate=True))
    if len(raw)!=2*size:raise ValueError('Adena fixture length')
    a,b=(np.unpackbits(np.frombuffer(bits,np.uint8),count=h*w).reshape(h,w).astype(bool)
         for bits in (raw[:size],raw[size:]))
    if np.any(b & ~a):raise ValueError('Non-nested reward masks')
    return a,b

def run_final_bundle():
    loot=run_snapshot_loot(loot_cases())
    a,b=adena_masks()
    row=reward_row('adena',a,b)
    reward={}
    paired._paired_packed.cache_clear();shadow._shadow_word.cache_clear()
    try:
        for name,reader in (('strict',strict.candidate_details),('expanded',shadow.candidate_details)):
            value,reason=reader(row,'adena')
            reward[name]=dict(expected=(58,),candidate=value,reason=reason,outcome=classify(value,(58,)))
    finally:
        paired._paired_packed.cache_clear();shadow._shadow_word.cache_clear()
    return dict(scope='Final 0.63.45 uncertain-message replay; four exact repeated snapshot suffixes excluded. No training, full item claims or live authority.',
                loot=loot,adena58=reward)
