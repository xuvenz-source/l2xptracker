"""Three independently reviewed Bone Arrow rows from 0.63.64, offline only.

Original archive SHA256 68932a38f797a8edc025867eb46c2f10191833c4d1e4ae868bbf34fa44e7850f.
Only paired yellow foreground masks retained; reconstructed RGB is a mask
carrier, not original OCR input. No item dictionary or expected label
is provided to the recognition paths. All three rows are reserved controls.
"""
import base64,hashlib,zlib
import numpy as np
from shared_item import _item_layout_details,paired_personal_stack_details
from paired_glyphs import paired_word_details
from native_item_composition import decode_name,name_indexes
from adena_digits_1053 import decode
from adena_digits_06364_replay import candidate

DATA='eNrt1s9r02AYwPE3b17XLNSZdJ00o8S3WehEdtDooUKRrL7rUhirggePG/TgscNLjy2jkI3NkQwEPfhjinr06MFDlQktCP4DImUreK162s28jVOEt102hlTte8ibw3PJy/vhGwD+1SUsANjZMQIAl9qq947YoxADju5I8h4SREIZgBB7lHvcMl+2JsHup6WpVImDaPZuHK4+38KM2esuJsNJs3EJOQbhh2DSuseRbI41KlUlLezizOqQ5WjgTWUnalUi2tg11ndlbNnItRMzip53ADbXxcnaniy+YIyiBBGcWFnasl1dKEs4U40AYlc/so5ASSJrbSHsksYoMmPnJwor5WlSICbjCEIbcCKr8h8ut+wvzVL7jEpKeEvVMBis/oeQKh4ThMR2B8LOTwinKQStKwQ9MAREIUAKYZpCKAeEUD00hBtMCJoHwfQg5CLIlDoQuG4QTnYgbChPfQhxCiE+gPB3FEEIDiEcoAjffAjijyJoBxWhwA8HL0I9eBEmm8cJgRYhR4sg9SzCul8EH4IwKEKfQ8C/FeGwEPhARRD3iwB6FCGKHI14ELxLHqwIVvAiHAVC9OAiUAggWBEEdVCEP7+kmn+ZJVMAwFxqpunNYI8icx+C98DhmOxtI+xR/mq9slif5z6/3rlZbHu/RhtTqRNjedYtAE90047MVe7fGtYKde/X6L1jQHvNZY0uipgoulmNhj0IHOS3zzpQJ+cedYFQ2GxmVg3rocYtc+PRfOVrdwjaBZCYkXVL5pZBVdTBiiy+Yh2BMSdsxmrKsxU3KVSWQbYxCt7adbvMgHBKRbNr6dCD2w15t7bXvpK229MkzTyCweo3CMXgEJDQE4LdgfBuH8IdCmG+FwSXQrA9CHPdISSOCgFy4qEhMItg0CLUFN3+BQF2gTAyjrIUwsWcDyFFIaT+HwjfARYGPzQ='
DIGEST='2e1c0cb7f96136ad13e4f8bfaa016c09f1c492f98192730da9e86c0728faac2e'
SAMPLES=((2,33),(9,34),(11,22))
SHAPE=(18,345)
BYTES=(18*345+7)//8


def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=len(SAMPLES)*2*BYTES or hashlib.sha256(raw).hexdigest()!=DIGEST:
        raise ValueError('06364 arrow evidence digest')
    for i,(source,qty) in enumerate(SAMPLES):
        lo,hi=(np.unpackbits(np.frombuffer(raw[(2*i+j)*BYTES:(2*i+j+1)*BYTES],np.uint8),
                    count=18*345).reshape(SHAPE).astype(bool) for j in (0,1))
        if np.any(hi&~lo):raise ValueError('Non-nested foreground')
        row=np.zeros((*SHAPE,3),np.uint8)
        row[lo]=(180,180,0);row[hi]=(255,255,0)
        yield source,qty,row


def inspect(row):
    """Compare quantity and name words independently, never credit a reward."""
    layout,reason=_item_layout_details(row,'adena')
    if layout is None:return dict(reason=reason)
    low,high,spans=layout
    if len(spans)!=6 or low.shape[0]!=9:return dict(reason='unsupported_layout')
    tokens=[paired_word_details(low[:,a:b],high[:,a:b],'adena') for a,b in spans]
    a,b=spans[3];lo,hi=low[:,a:b],high[:,a:b]
    quantities=dict(baseline=decode(lo,hi),eight_overlay=candidate(lo,hi),
                    all_digits=candidate(lo,hi,all_digits=True))
    # No quantity or prefix is repaired using the expected name. The
    # complete stack comparison retains its original strict gates.
    idx=name_indexes('adena',9)
    names=[decode_name(low[:,a:b],high[:,a:b],'adena',idx) for a,b in spans[4:]]
    full=paired_personal_stack_details(row,'adena',_layout_for=lambda:layout)
    return dict(reason='inspected',tokens=tokens,quantities=quantities,
                name_words=names,full=full)
