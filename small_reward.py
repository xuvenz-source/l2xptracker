"""Exact dual-threshold Small chat reward recognition.

Only binary word/digit glyphs from fourteen visually verified reward rows.
No screenshots, player names or game background are stored. Unknown or
ambiguous shapes abstain; no guessed digits or generated-font substitutions.
"""
import base64
import json
import zlib
from functools import lru_cache
from chat_native import colour_mask, parts, signature

DATA='eNrNls9u2zAMxt8l52IgKVqmfNsbFNhlw9CDq9jYLt1WoGuBou++T3+cpIiTuMlWLAcnJUWKovj73OdVvx7u+o6NVt3z6rH78uNh1X1dhSehzjwRqeLhrWUWi4GZrHn1yLaW1rS6elOUQ5QdiAono26uUOu3/vdQi206o/TR/JToAoU1k2gIZk7UosYg7SCqXlCUODazNVtrNdnQ398N65LOtR1NH5t+NNFZf0sDjwF5Ffk4pRb8tjGmct2gHmcwwwJnkhcxo14scrG1fNaFucNbc+MQ6y6U+n3XOjHP1oxoRkvF6ScnmmNusAGnlxL52H1MY/Bhc3yeiuNYe0o9D85QI+Em0FElQzm4KaGI4nQMsKbOwhEQ3rBL9QbDFiNq1M3xL83NZ+cO5+XO3Wun7o0R0yhMKmxaW+uKs+lGmNF3FTdWFxeXdjJI/kwOmmJa7TGN0bvNTdnW5Z2lB0+uZrNTFB7STjLA9XI1gRyaGZBpgksLkrYIZPkrUW8UjUVRy/EHozyLP52NP2dEraQ+hChlRG2LqF+E/3m59/GXRfg31XkYf9rHSDMsoIUqRjqPv1SM/CFEaRb/v5ObL899En/ax79N+GMMt5S/G/5PPztxR9kncoksmiEr29wuj9soWxC1gEdLPOJiCo9pfinzSIVHSjyiQqslnMwQVcOhDLmcPv56+H5fmGZ5Ul/B423a8ndL3kUL0BwXU37MgpExhTwIaVAaKUNvmBbbmr1QMePLm3fqQ3qp6LRJ/ezuVb9xxncsaVhU0u4kazdgwilpbrmPbPDVsDekkocU/rx21zTNrewSwnnPsf7n8fm6+Fg6YIuzYLTSKwBSz7HBqIVcZE6NNXZsTbn4u6rjHHJ/pUhsA7GHgKKJaBCahRo1jRGw9xjk/jWwrmsCXh+ZrlfSCvVN0qoYNakH3hibasxlfLquesoKycU1QmE4qwtePumKqUk3gXOQlj102oPMo0K7HaE0dESASOdkISYBguDVy9iYdpVCFykFzzDPh5XiSFQ4GXWpvtAyfaEz1IELivz/qcP7lXRQHfbFgNyeGNCMPkyrztEHyew3c/qwWeNn1hzXB/cP9GGBFNDFUkAnpeDm5eUPpY2Sqg=='
PATTERNS={'xp':('You','have','acquired',None,'XP','and',None,'SP.'),
          'adena':('You','have','earned',None,'Adena.')}
THRESHOLDS={'xp':(235,245),'adena':(180,195)}

@lru_cache(maxsize=1)
def library():
    raw=json.loads(zlib.decompress(base64.b64decode(DATA)))
    return {key:{label:frozenset((s.split(':')[0],int(s.split(':')[1],16)) for s in masks)
                 for label,masks in words.items()} for key,words in raw.items()}

def recognise_mask(mask,kind,threshold):
    if mask.ndim!=2 or mask.shape[0]!=18 or mask.shape[1]<30:return None
    if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None
    pattern=PATTERNS[kind]
    words=parts(mask,4)
    if len(words)!=len(pattern) or any(not 4<=b-c<=9 for (_,c),(b,_) in zip(words,words[1:])):return None
    data=library()[f'{kind}:{threshold}']
    values=[]
    for label,(a,b) in zip(pattern,words):
        word=mask[:,a:b]
        if label is not None:
            if signature(word) not in data.get('w:'+label,()):return None
            continue
        digits=parts(word,1)
        if not 1<=len(digits)<=7 or any(not 1<=b-c<=4 for (_,c),(b,_) in zip(digits,digits[1:])):return None
        text=''
        for left,right in digits:
            sig=signature(word[:,left:right])
            choices=[d for d in '0123456789' if sig in data.get('d:'+d,())]
            if len(choices)!=1:return None
            text+=choices[0]
        if len(text)>1 and text.startswith('0'):return None
        values.append(int(text))
    if not values or values[0]<=0:return None
    return tuple(values)

def recognise(row,kind):
    if kind not in THRESHOLDS or getattr(row,'ndim',None)!=3 or row.shape[0]!=18 or row.shape[2]!=3:return None
    results=[recognise_mask(colour_mask(row,kind,t),kind,t) for t in THRESHOLDS[kind]]
    return results[0] if results[0] is not None and results[0]==results[1] else None
