"""Exact dual-threshold Small chat reward recognition.

Only binary word/digit glyphs from fourteen visually verified reward rows.
No screenshots, player names or game background are stored. Unknown or
ambiguous shapes abstain; no guessed digits or generated-font substitutions.
"""
import base64
import json
import zlib
from functools import lru_cache
from chat_native import colour_mask, parts, signature, reward_mask_reader
from glyph_core import ink_bounds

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
    if mask.ndim!=2 or not (14 if kind=='xp' else 11)<=mask.shape[0]<=40 or mask.shape[1]<30:return None
    if mask.shape[0]!=18:
        import numpy as np
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1!=(12 if kind=='xp' else 9):return None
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

# Exact complete reward pairs from visually verified 16-pixel chat rows
# in the v0.63.7 diagnostic archive. These are specific to the complete
# 321 XP / 12 SP line, not general digit substitutions. The full paired
# masks (including the acquired descender) must match even at the bottom
# edge, where this native crop sometimes has only one foreground pixel.
XP16_PAIRS=frozenset((
    ('143c42770e38f4e64346393e6823c3d4b58a5a95282d97e3956cdf45236c1537','02046d4bc45f36d1a872c57e284b672e29b69571040c22aae46af40355640536'),
    ('f3e91ae5db352d4f6d939c3f34a80da1ed152194df45e41fe36ec27b5b20fe7f','cd87e63667e9682c6f464e2b06f5622b7d02a9ce237cd626d87af7d0e308e041'),
    ('e85a4efd1aa541645340324ec24eef0ecf9a362ef5efe451b68a96968b703d7c','3fbcd2c42f7996be418221995a88b3e0b46a20e2e848520889942c6f3cfe1067'),
    ('839a5609a0adf25eb2a151d90676de2153d5486a9bff605e2d4adf95cd50ee74','3fbcd2c42f7996be418221995a88b3e0b46a20e2e848520889942c6f3cfe1067'),
))

# Distinct complete pairs from visually verified v0.63.10 reward rows.
XP16_292_PAIRS=frozenset((
    # Verified complete 292 XP/11 SP pairs from nine 17px rows in v0.63.16.
    ('473d6f881f31e2b058e7dcea4d596df85d0ef1fdab571eedf26506786aa7ba52','cf5d0265ae645f71a1b5b20db0d4e4efefaa7f4d35cff223f321d17adf3cee2e'),
    ('560a14c51fbfdc7e9cd0dcd28855ad7c6b62a1a4275241deca16c9b86646b399','6cd242038cd1355539f84cf489a4f10a2d527a2ab934b809d3277ad348fa5282'),
    ('5ae2729f550deda1a09f246d25289bc8168fcbadd21b8667d01dd2da4fbdfcde','133c6b8edbd4c630c9e3e9910b0290dfbabb2d8320ee52eb8e81d6d946db2364'),
    ('76d4750cc3ca3253c3ae3c47755f0498acf792066269210d15c90b65da1b516d','133c6b8edbd4c630c9e3e9910b0290dfbabb2d8320ee52eb8e81d6d946db2364'),
    ('76d4750cc3ca3253c3ae3c47755f0498acf792066269210d15c90b65da1b516d','422446f1810dae9c7c796851994be0ed08bf0fd4cacded904c42ebd430ec0657'),
    ('8321da7fbea05e881af2e3a9612feebbc9bf38606169c108b1840adfe2193686','ab8a58088941625a457dbeed3dbe6644c0503f4e416348d163bb3cfa144c2be6'),
    ('a10ffb439481ddfaaf79ffd0fcdc3a94caf9f4707a388b7a561069d9206c360c','422446f1810dae9c7c796851994be0ed08bf0fd4cacded904c42ebd430ec0657'),
    ('a10ffb439481ddfaaf79ffd0fcdc3a94caf9f4707a388b7a561069d9206c360c','cf5d0265ae645f71a1b5b20db0d4e4efefaa7f4d35cff223f321d17adf3cee2e'),
    ('b8bfa54f9cc162b0a42fd43cfaf8da3c3d9a00cca909d3b40f332d47fcd68217','cf5d0265ae645f71a1b5b20db0d4e4efefaa7f4d35cff223f321d17adf3cee2e'),
    ('424334e58ad7d3e01016fe97cca86e16faac6529e2b46d5350e4e174eb4caf7a','40f393fac96d79e62134f275beb4580ec77d054b17d77936b31fcc5c696c6959'),
    ('8321da7fbea05e881af2e3a9612feebbc9bf38606169c108b1840adfe2193686','203404d3602e722ae24225d9e24a1631f7f2c2972cbdfd8d21d1cc9fa3d816d7'),
    ('bf70f496de4e90b990becd8ff3c16bf42400b49e8eb29121a46b66f4a6610220','cf5d0265ae645f71a1b5b20db0d4e4efefaa7f4d35cff223f321d17adf3cee2e'),
    ('f4475fcc471d38c73393d017363519533a39cfd934aa930bf8f85dcd1b359d60','89fa6f0e6ed1564369fba6476dba1c43131f3327d9fd5295f646678f5c05649c'),
))
ADENA16_PAIRS={
    ('e90bb9eca1e7f9dacdf6f07d346cc5c16860b8770628586e9ba31b4014aaddeb','b91f9498f94245a0ce6bbc37666c467157d72c7b2e98050aa2988c8912eb1cca'):(133,),
    ('db4d10da65efd13fef54badf798feb4d3b2caefb5cc7874decdc55a26aa1f04e','d997b205ce000c48d2a08162f24cca27a9a86121c18e667e7c2d65bd958746c1'):(139,),
}

# 0.63.30 evidence, rows 01/04/06. Complete verified foreground
# pairs; do not generalize the 6/8 or trailing-digit OCR disagreements.
ADENA_06330_PAIRS={
    (9,169):{
        ('04bd9889f4babd4455ed9e74da2797e57cb7633a62cdb57dcf8dedf2d6642498','516f0baa5081c64a51ff9d1801ad74b0c018addba39a44f82bdd38028a5d238a'):(128,),
        ('e009df0afcbcd57457efff2aab63d37b6e449ffa2f8615e168fcd6162279a2f9','92eb214c3a6d317329bb0645212c428718948fb06ff284c714f9167dc9970648'):(128,),
    },
    (9,170):{
        ('eb70fdc67d71edd8f928cc8d0540d93d013fcccc28a4c96c9be123567cf6b4b4','e0df6185172ed00acd2a55eaa42cf85cb7ed4b5ae8bd40364349d6e0c554a630'):(163,),
    },
}
# 0.63.30 rows 02/03/05, 360 XP and 15 SP, including complete
# acquired descender touching the lower edge in row 05.
XP_06330_PAIRS=frozenset((
    ('70ed3796a22ea6f53b607b10d22ab551e46f73eed904cd941086cb26d3df25c7','b3db62304025a46628b7ee2db5c3e67e59613c1c7c3a517fae1f37a7ffb18a15'),
    ('3df2a7df93a8fe4169c7f1b49465462f239884d492a948775564527783e0dc49','c49da413864773d3b6af88063bd7014fd2d572b754fc645f2741eae6b949e44a'),
    ('c8977dcc2e8815b548ab5358faca04b2e77e06df972a0578b7af8f005730edf4','ddd561e5b5184d666dc6c0d8ce8304d6645432937fe544c6b242e4391eed4b31'),
))

def recognise_adena16(row,*,_mask_for=None):
    from chat_native import complete_mask_pair
    masks=[colour_mask(row,'adena',t) if _mask_for is None else _mask_for(t) for t in THRESHOLDS['adena']]
    pair=complete_mask_pair(masks,(9,170))
    value=ADENA16_PAIRS.get(pair) or ADENA_06330_PAIRS[(9,170)].get(pair)
    if value is not None:return value
    return ADENA_06330_PAIRS[(9,169)].get(complete_mask_pair(masks,(9,169)))

def recognise_xp16(row,*,_mask_for=None):
    import hashlib
    import numpy as np
    pair=[];shape=None
    for threshold in THRESHOLDS['xp']:
        mask=colour_mask(row,'xp',threshold) if _mask_for is None else _mask_for(threshold)
        if mask[0].any() or mask[:,0].any() or mask[:,-1].any():return None
        bounds=ink_bounds(mask)
        if bounds is None:return None
        top,bottom,left,right=bounds
        current=(bottom-top,right-left)
        if current not in ((12,208),(12,207)) or shape is not None and shape!=current:return None
        shape=current
        # Only the observed isolated descender may meet the lower edge.
        # The exact full-mask match below also requires that pixel.
        if bottom==row.shape[0] and (row.shape[0] not in (16,17) or np.flatnonzero(mask[-1]).tolist()!=[left+74]):return None
        pair.append(hashlib.sha256(np.packbits(mask[top:bottom,left:right]).tobytes()).hexdigest())
    pair=tuple(pair)
    if shape==(12,207):return (360,15) if pair in XP_06330_PAIRS else None
    if pair in XP16_PAIRS:return (321,12)
    if pair in XP16_292_PAIRS:return (292,11)
    return None

# Exact word and individual digit variants extracted from five visually
# confirmed Small-font XP lines at measured 18-pixel pitch (v0.63.11).
# Padding/row pitch is independent of glyph geometry.
XP_SMALL_GLYPHS={
    235:{
        'w:You':('9x20:80000440000031128091108511085110851100911030d0','9x20:80000440000831128091108511085110851100911030d0'),
        'w:have':('9x25:8000004000002c3908d102001881248444807e24402112230088d00380','9x25:8000004000002c3908d102001881248444907e24402112230088d00380','9x25:8000004000002c3908d102001881248c44907e24402112230088d00380'),
        'w:acquired':('12x46:000000100004000000000017063c8928c3c2001224808109044892204524112248f9189044892204620112248011686346920e340001000000000004000000000010000000',
                      '12x46:000000100004000000000017063c8928c3c2001224808109044892224524112248f9189044892204620112248011686346920e340001000000000004000000000010000000',
                      '12x46:000000100004000000000017063c8928c3c2011224808109044892204524112248f9189044892204620112248011686346920e340001000000000004000000000010000000',),
        'd:2':('9x5:7042110000f8','9x5:7042111000f8'),
        'd:9':('9x6:30286184d00260','9x6:30286185d00260','9x6:32286184d00260'),
        'w:XP':('9x12:01c89051171121071c5108900100','9x12:81c89051171121071c5108900100'),
        'w:and':('9x19:0000200005c5878488109122922462448c48916911a0',),
        'd:1':('9x3:592492e0','9x4:2e22222270'),
        'w:SP.':('9x14:39c20408112044310017005000417104','9x14:79c20408112044310017005000417104'),
    },
    245:{
        'w:You':('9x20:80000440000031128011108511085110851100111030d0','9x20:80000440000031128011108511085110851100911030d0'),
        'w:have':('9x25:8000004000002c3900d102001881248444807e24402112230088d00300','9x25:8000004000002c3900d102001881248444807e24402112230088d00380'),
        'w:acquired':('12x46:000000100004000000000017063c8928c1c2001224808109044892204524112248f9189044892204620112248011686346920c340001000000000004000000000010000000',
                      '12x46:000000100004000000000017063c8928c3c2001224808109044892204524112248f9189044892204620112248011686346920c340001000000000004000000000010000000',),
        'd:2':('9x5:7042110000f8',),
        'd:9':('9x6:30286184d00260',),
        'w:XP':('9x12:01c89051121121071c5108900100','9x12:01c89051161121071c5108900100','9x12:01c89051171121071c5108900100'),
        'w:and':('9x19:0000200005c5838488109122922462448c48916911a0','9x19:0000200005c5878488109122922462448c48916911a0'),
        'd:1':('9x3:592492e0',),
        'w:SP.':('9x14:39c20408112044310007005000417104','9x14:39c20408112044310017005000417104'),
    },
}

def merge_small_library(kind,threshold,verified):
    from chat_native import library as native_library
    data={}
    for source in (library().get(f'{kind}:{threshold}',{}),
                   native_library().get(f'Small:{kind}:{threshold}',{})):
        for label,variants in source.items():
            data.setdefault(label,set()).update(variants)
    for label,variants in verified[threshold].items():
        data.setdefault(label,set()).update((v.split(':')[0],int(v.split(':')[1],16)) for v in variants)
    return data

@lru_cache(maxsize=2)
def small_xp_library(threshold):
    data=merge_small_library('xp',threshold,XP_SMALL_GLYPHS)
    # Exact, threshold-scoped additions. A competing label in the
    # merged index always vetoes the addition. The 7 was witnessed
    # repeatedly in the 08:33/09:13/10:05 evidence.
    # The 11:06 evidence contains a new lower-threshold 6 in four
    # partials; the other 6 form already exists at both thresholds
    # in the historical padded reader and is also present in the
    # two native success controls. Consolidate that verified form
    # here to avoid falling through to the padded reader.
    variants={
        235:(('6','19002c82185030'),('6','19002c82184030')),
        245:(('7','fc108210420040'),('6','19002c82184030')),
    }
    for digit,bits in variants.get(threshold,()):
        label='d:'+digit
        sig=('9x6',int(bits,16))
        labels={key for key,values in data.items() if sig in values}
        if labels<={label}:
            data.setdefault(label,set()).add(sig)
    # 13:28 evidence: the lower-threshold 9 appeared in all six
    # partial rows (10 digit occurrences). Two upper-threshold context
    # words were already exact in the historical padded reader.
    # Check every existing label in BOTH libraries before consolidation.
    from xp_exact17 import verified,historical
    historical_sources=(verified(threshold),historical()[threshold])
    additions={
        235:(
            ('d:9','9x6:32286185d00260',False),
            # 14:41 final evidence repeats this SP word from 11:06 row 09.
            ('w:SP.','9x14:79c20408112044312017005000417104',False),
            # Historical exact word masks witnessed again in final XP rows.
            ('w:have','9x25:8000004000002c3908d102401881248c44907e24442112230088d00380',True),
            ('w:acquired','12x46:000000100004000000000017063c8928c3c2011224809109044892224524112248f9189044892204624112248011686346920e340001000000000004000000000010000000',True),
            ('w:acquired','12x46:000000100004000000000017063c8928c3c2011224808109044892224524112248f9189044892204624112248011686346920e340001000000000004000000000010000000',True),
            ('w:XP','9x12:81c89051171121271c5108900100',True),
            ('w:and','9x19:0000200005c5878489109122922462448c48916911a0',True),
        ),
        245:(
            ('d:5','9x5:fc21c00422e0',True),
            ('w:XP','9x12:81c89051171121071c5108900100',True),
            ('w:have','9x25:8000004000002c3908d102001881248444807e24402112230088d00380',True),
            ('w:acquired','12x46:000000100004000000000017063c8928c3c2001224808109044892204524112248f9189044892204620112248011686346920e340001000000000004000000000010000000',True),
        ),
    }
    for label,encoded,known in additions.get(threshold,()):
        shape,bits=encoded.split(':');sig=(shape,int(bits,16))
        old={key for source in historical_sources for key,values in source.items() if sig in values}
        labels={key for key,values in data.items() if sig in values}|old
        if labels<={label} and (not known or old=={label}):
            data.setdefault(label,set()).add(sig)
    return data

def small_reject(kind,reason):
    # Experimental aggregate diagnostics only; no text, amounts or images.
    # Each observation is a threshold-level attempt, not a unique reward.
    from experimental_tahoma import active,count
    if active():count('small_'+kind+'_mask_'+reason)
    return None

def recognise_small_xp_mask(mask,threshold):
    import numpy as np
    if mask.ndim!=2 or not 14<=mask.shape[0]<=40 or mask.shape[1]<30:return small_reject('xp','unsupported_geometry')
    if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return small_reject('xp','edge_pixels')
    ys=np.flatnonzero(mask.any(1))
    if not len(ys) or int(ys[-1]-ys[0])+1!=12:return small_reject('xp','glyph_height')
    # A four-pixel inter-digit gap (notably "11") must stay inside
    # its numeric word. A genuine word boundary has at least five blanks.
    words=parts(mask,5)
    if len(words)!=8 or any(not 5<=b-c<=9 for (_,c),(b,_) in zip(words,words[1:])):return small_reject('xp','word_spacing')
    data=small_xp_library(threshold);values=[]
    for label,(a,b) in zip(PATTERNS['xp'],words):
        word=mask[:,a:b]
        if label is not None:
            if signature(word) not in data.get('w:'+label,()):return small_reject('xp','unknown_word')
        else:
            digits=parts(word,1)
            if not 1<=len(digits)<=7 or any(not 1<=b-c<=4 for (_,c),(b,_) in zip(digits,digits[1:])):return small_reject('xp','digit_spacing')
            text=''
            for left,right in digits:
                sig=signature(word[:,left:right])
                if sig is None or not sig[0].startswith('9x'):return small_reject('xp','digit_height')
                choices=[d for d in '0123456789' if sig in data.get('d:'+d,())]
                if len(choices)!=1:return small_reject('xp','unknown_digit' if not choices else 'ambiguous_digit')
                text+=choices[0]
            if len(text)>1 and text.startswith('0'):return small_reject('xp','leading_zero')
            values.append(int(text))
    return tuple(values) if values[0]>0 else None

def recognise_small_xp(row):
    reads=[recognise_small_xp_mask(colour_mask(row,'xp',t),t) for t in THRESHOLDS['xp']]
    if reads[0] is not None and reads[1] is not None and reads[0]!=reads[1]:
        from experimental_tahoma import active,count
        if active():count('small_xp_threshold_conflict')
    return reads[0] if reads[0] is not None and reads[0]==reads[1] else None

# Verified Small-font obtained-Adena glyphs from the 143 and 135 Adena
# native rows. Keep thresholds separate and do not mix XP digit masks.
ADENA_SMALL_GLYPHS={
180:{
'w:You':('9x20:86000440006879128c9110851108511085110c931078f0','9x20:86000440006879128c9130851108511085110c931078f0'),
'w:have':('9x25:8000004000002c3909d102499883248c4c927e24462112631888f18780','9x25:8000004000003c3909d102499883248c4c927e24462112631888f18780'),
'w:obtained':('9x46:0104008000040410000000179ef389e1c3f34d01244c9985140c91224614519244f9185144491204724d11244c1179e73c911e3c','9x46:0104008000040410000000179ef389e1c3f34d01244c9985140c91224614519244f9185144491204734d13244c1379e73c911e3c'),
'd:1':('9x4:2e222222f0',),'d:4':('9x6:1862928bf08208',),'d:3':('9x5:f042618423f0','9x5:f042618433f0'),'d:5':('9x5:fc21e18423f0',),
'w:Adena.':('9x37:1008000001c04000000a1e38f0e051932440844891220c3e44f913a11224089118513044998278f223c8','9x37:1808000001c04000000a1e38f0e051932440844891220c3e44f913211224089110513044998278f223c8'),
},
195:{
'w:You':('9x20:82000440006871128c9110851108511085110c911070d0','9x20:86000440006879128c9110851108511085110c931070d0'),
'w:have':('9x25:8000004000002c3909d102491883248c4c927e24462112231088d18780','9x25:8000004000002c3909d102491883248c4c927e24462112231888d18780'),
'w:obtained':('9x46:01040080000404100000001716f38961c3f24501244c9185140c91224614519244f9185144491204724911244c1171e334911e3c','9x46:01040080000404100000001716f38961c3f24d01244c9185140c91224614519244f9185144491204724911244c1179e334911e3c'),
'd:1':('9x4:2e222222f0',),'d:4':('9x6:0862928bf08208',),'d:3':('9x5:f042618423f0',),'d:5':('9x5:fc21e18422e0',),
'w:Adena.':('9x37:1008000001c04000000a1e38b0e051132440844891220c3e44f913211224089110513044898278f22348','9x37:1008000001c04000000a1e38b0e051932440844891220c3e44f913211224089100513044898278f22348'),
}}

# The final v0.63.13 Adena evidence has a four-column gap before
# Adena. Keep both observed boundary layouts, but require full grammar.
ADENA_06313={
180:{
'w:You':('9x20:86000440006871128c9110851108511085110c911070d0',),
'w:have':('9x25:8000004000002c3909d102499883248c4e927e24462112631888f18780','9x25:8000004000002c3909d102499883248c4c927e24462112631888d18780'),
'w:obtained':('9x46:0104008000040410000000179ef38961c3f24d01244c9985140c91224614519244f9185144491204724d11244c1179e734911e3c','9x46:01040080000404100000001716f38961c3f24d01244c9185140c91224614519244f9185144491204724911244c1171e334911e3c','9x46:01040080000404100000001716f38961c3f24d01244c9185140491224614519244f9185144491204724911244c1171e334911e3c'),
'd:2':('9x5:7042111198f8',),'d:8':('9x5:7463a7463370','9x5:746387463170'),
'w:Adena.':('9x37:1008000001c04000000a1e38f0e051932440844891220c3e44f913211224089110513044898278f223c8','9x37:1008000001c04000000a1e38b0e051132440844891220c3e44f913211224089100513044898278f22348'),
},
195:{
'w:You':('9x20:86000440006871128c9110851108511085110c911070d0','9x20:8000044000487112889110851108511085110c911070d0'),
'w:have':('9x25:8000004000002c3909d102491881248c4c927e24462112231088d18780','9x25:8000004000002c3909d102499883248c4c927e24462112231088d18780'),
'w:obtained':('9x46:01040080000404100000001716f38961c3f24d01244c9185140491224614519244f9185144491204724911244c1171e334911e3c','9x46:01040080000404100000001716f38961c3e2450124489185140491224614519244f918514449120472491124481171e334911e34'),
'd:3':('9x5:7042608422f0',),'d:2':('9x5:7042111190f8',),'d:8':('9x5:746387463170',),
'w:Adena.':('9x37:1008000001c04000000a1e38b0e051132440804891220c3e44f913211224089110512044898278f22348','9x37:1008000000c04000000a1e38b0e04112244080489122043e44f913211224089100512044898268f22348'),
}}
for threshold,labels in ADENA_06313.items():
    for label,variants in labels.items():
        ADENA_SMALL_GLYPHS[threshold][label]=ADENA_SMALL_GLYPHS[threshold].get(label,())+variants

# Native 98 Adena evidence, v0.63.14. Exact threshold-specific
# glyphs only; never substitute 9 for 8 in OCR text.
ADENA_06314={
180:{
'w:You':('9x20:86000440006871128c9110851108511085110c931078d0',),
'w:have':('9x25:8000004000002c3909d102499883248c4c927e24462112231888d18780',),
'w:obtained':('9x46:0104008000040410000000171ef38961c3f24d01244c9985140c91224614519244f9185144491204724911244c1179e334911e3c',),
'd:9':('9x6:73286185f00270',),'d:8':('9x5:7463a7463170',),
'w:Adena.':('9x37:1008000001c04000000a1e38b0e051932440844891220c3e44f913211224089110513044898278f22348',),
},
195:{
'w:You':('9x20:82000440004871128c9110851108511085110c911070d0',),
'w:have':('9x25:8000004000002c3909d102491881248c4c927e24462112231088d18780',),
'w:obtained':('9x46:01040080000404100000001716f38961c3f2450124489185140491224614519244f918514449120472491124481171e334911e34',),
'd:9':('9x6:72286185f00270',),'d:8':('9x5:746387463170',),
'w:Adena.':('9x37:1008000000c04000000a1e38b0e05112244080489122043e44f913211224089100512044898268f22348',),
}}
for threshold,labels in ADENA_06314.items():
    for label,variants in labels.items():
        ADENA_SMALL_GLYPHS[threshold][label]=ADENA_SMALL_GLYPHS[threshold].get(label,())+variants

# Exact word/digit variants from the four final v0.63.15 Adena rows.
_ADENA_06315='eNrFlUtu3DAMhu/i9aDgyxKlXY9RFFk4kox2k2zapkCQu5fyI0imnoztmWm10EIUf0oi9fG5QYUmPjdP8cvjzyZ+bcJvgqgOAERscuoDkqaACNq+m1JgBK8ZmsN2r/5DL97hlRe88ux1d7Abfut+lemKbVSoQ4aZEgcIGYEkBFUm0SQpkC8k4giRiFFVM6rX6Qj7FPoLFNwZBV5SKCcVhid5vP/RfX8oeXwWcRGwqumoKgjjQI+uZw0OE/ckGdAkk0VpUSw3djtxKC0GW+4D1mURWwbxdhgcdiP6UJhrTRROwwU+iBfKleLJzeNZ4b3G8zvux6fj5fXxLJ054pTHSIWGMZZ+jjQa2uhBrBLQQvU6mvTVJI67OrGfquNzLg/dp9HOPuJ0EcA0lRx0FlvvoYC9TT0VqIjW80PiMpydh+I3Q2VBa3+0blCyX2lfQnR4p5top+tpa8tVO2zQ7i/RHvISxnd30TOps329QcJP+fSzsU/GOsKaVZXJyHNGe1s2T2GudfByaDC0C7CnGaWiHk9i2yYPb2BPbwC83svd0GtuR+thbzjERVTDBtjjjdoFXKPh5Ith3w5w0pFCIKvgqwYnXA/fxebyf+Kl1fHCP4x33My2wR5PwF7rhOdgD0vQrIc2fsEENvkbbGC7aBfsj7TTsva+RoJ8Thsv1d7aAI9gT5fCnkbYv/wB0r2p6g=='
for _threshold,_labels in json.loads(zlib.decompress(base64.b64decode(_ADENA_06315))).items():
    for _label,_variants in _labels.items():
        _group=ADENA_SMALL_GLYPHS[int(_threshold)]
        _group[_label]=tuple(dict.fromkeys((*_group.get(_label,()),*_variants)))

# Verified v0.63.16 128/118/138 Adena at native 18px pitch.
_ADENA_06316='eNrFVMtuHCEQ/Jc5r6J+DTTc8hlW5MMYGCUX++LEliz/exoYa3flWe/sOpE5cGigin5UvQyoMMSX4SnePPwe4o8hPBNEdQAgYptTH5A0BUTQ8WhLgRG8zjDsTr/i069ud8b6c/pTFtoxKtQlbafEAUJGIAlBlUk0SQrkC4k4QiRiVNUZ1evyhUsR3DUI5SRCS+jh7nH6dV9yT0pcBKxo2lEFoS/0ocyswWHimSQDGmQylhHFamTZiUMZMVh4DljDIhYG8XYbud7GCuK59qZwagn8Dz42Plzhs3RzxCXPSIXa6o3NkfrBGGdIVik0qln7kb4deXE8eSnMvte/hso+1Ar6PZf76Vt/wj7ikhtgWroEk31H76CAfb8WBlREa0qQuLR0uM2LHdQxHm0o6wUlG0OboqSN+19ga8cOF2DP+AnsVk7eV1rIoQpxbcLrbsAwrmib3lQq6vGktm3zkNe1ff7VRdrGVW2Dav6Etrs75GuUiW5FKU0SIGeUGZpS1JRivWXZpswP+NImvq7MzXzBXe08e77D/DY6gbf5/NgJzE4PnGAJnXUCWFNrzeNAUfJeUWC36MgJZKMT4Je6DKxhHzuBP3aC17994cyW'
for _threshold,_labels in json.loads(zlib.decompress(base64.b64decode(_ADENA_06316))).items():
    for _label,_variants in _labels.items():
        _group=ADENA_SMALL_GLYPHS[int(_threshold)]
        _group[_label]=tuple(dict.fromkeys((*_group.get(_label,()),*_variants)))

# Native v0.63.17 evidence: three 97 observations and corroborated 139/108.
# Exact threshold-specific words and individual digits; never infer a value
# from a whole-line OCR alias. Existing ambiguity checks remain unchanged.
_ADENA_06317='eNrFlM1u2zAMx9/F52DglyVKtz1GUezgyDa2S3vpPoCi7z5KdoKlsOeoiVEfdCClP0mT/L02qNDE1+Z3fHj+2cTHJvwhiOoAQMQOpz4gaQqIoO3FkQIjeB2hOay/4vVX3w4W9Xv3a5jDtlEhf1JOShwg9AgkIagyiSZJgfxAIo4QiRhVdUT1OqdQq+A2FLhOoRT0fHzpfjwN/VSUuAiY1XRSFYTpQx+GkTU4TDyS9IAmmSxKi2L/yKoTh9JiMPMYMJtFzAziLRkstzGLeM69GTiVAvaIx9Ij7xWvX6rv1nhcWV/4YDz/wf6d6uOLeDY+fQzT3Ljoj6Qm3o42yH6azn+Nko3lhT+9GJOtGNmGEarM0/i1H566L9MN9hHnQgDTPOLQWWw9wgCWa84KVERz/pB4KLlzWTZzZAa0ttGSt4Fsh20Fk5bU7qGt9drjntp4wz8pncGZAZEGKt84t4wnRxtzH511i/jkgpPLu87YkhyfG61nlzju8sHZ9XZoMLQbDMdVhtvhoV9mOP6X/PlVFcNxjeH9DQy/UKgjMLoFQmEFgdWIYaOSAXINMW6Olz4hXqiIt058qarvWgLfu3/vCEwZtvqOwHxhXCawTAQ+3AfLOCEIthGkZwTJlVjGTbyB3aIdtffKG5fyvgOWZRvLWLD89hd3KpNA'
for _threshold,_labels in json.loads(zlib.decompress(base64.b64decode(_ADENA_06317))).items():
    for _label,_variants in _labels.items():
        _group=ADENA_SMALL_GLYPHS[int(_threshold)]
        _group[_label]=_group.get(_label,())+tuple(_variants)


# Exact yellow word and digit variants from 0.63.21 rows 03,05,14,15.
# Visual amounts 28,48,46,49. No inferred values or whole-line templates.
_ADENA_06321 = {
  "180": {
    "w:You": [
      "9x20:86000440006879128c9110851108511085110c931078d0",
      "9x20:86000440006879128c9110851108511085110c931078f0",
      "9x20:86000440006879128c9130851108511085110c931078f0",
      "9x20:86000440006879138c9130851108511085110cd31078f0"
    ],
    "w:have": [
      "9x25:8000004000002c3909d102499883248c4c927e24462112231888f18780",
      "9x25:8000004000002c3909d102499883248c4e927e24462112231888f18780",
      "9x25:8000004000003c3909d102499883248c4c927e24462112631888f18780",
      "9x25:8000004000003c7909d102499883248c4e927e24462112631888f18780"
    ],
    "w:earned": [
      "9x37:0000000008000000005c38ab0e1f902444c99883222448fcc9113e46044889023826444c1178f2223c78",
      "9x37:0000000008000000005c38af0e1f902444c99883222448fcc9113e46044889023826444c1178f2223c78",
      "9x37:0000000008000000005c78eb0e1f902444c99883222448fce9113e46044889023826444c1178f2223c78"
    ],
    "d:2": [
      "9x5:f0c2111998f8"
    ],
    "d:8": [
      "9x5:7463a74e3370"
    ],
    "w:Adena.": [
      "9x37:1008000001c04000000a1e38b0e051932440844891220c3e44f913211224089110513044898278f22348",
      "9x37:1008000001c04000000a1e38b0e051932440844891220c3e44f913211224089118533044898278f223c8",
      "9x37:1008000001c04000000a1e38f0e051932440844891220c3e44f913211224089110513044898278f223c8",
      "9x37:1008000001c04000000a1e38f0e051932440844891220c3e44f913211224089110513044998278f223c8"
    ],
    "d:4": [
      "9x6:0862928bf08208",
      "9x6:1862928bf08208"
    ],
    "d:6": [
      "9x6:39083e8e187378"
    ],
    "d:9": [
      "9x6:73286185f00270"
    ]
  },
  "195": {
    "w:You": [
      "9x20:82000440004871128c9110851108511085110c911070d0",
      "9x20:86000440006871128c9110851108511085110c931070d0",
      "9x20:86000440006871128c9110851108511085110c931078d0"
    ],
    "w:have": [
      "9x25:8000004000002c3909d102499883248c4c927e24462112231088d18780",
      "9x25:8000004000002c3909d102499883248c4c927e24462112231888d18780"
    ],
    "w:earned": [
      "9x37:0000000008000000005c38ab0e1f902444891883222448fcc9113e4604488902302244481178d2223c78",
      "9x37:0000000008000000005c38ab0e1f902444c91881222448fcc9113e46044889023822444c1178d2223c78",
      "9x37:0000000008000000005c38ab0e1f902444c91883222448fcc9113e46044889023822444c1178d2223c78",
      "9x37:0000000008000000005c38ab0e1f902444c99883222448fcc9113e46044889023822444c1178d2223c78"
    ],
    "d:2": [
      "9x5:7042111998f8"
    ],
    "d:8": [
      "9x5:746387463170",
      "9x5:7463a7463370"
    ],
    "w:Adena.": [
      "9x37:1008000001c04000000a1e38b0e05112244084489122043e44f913211224089100512044898278f22348",
      "9x37:1008000001c04000000a1e38b0e051132440804891220c3e44f913211224089100512044898278f22348",
      "9x37:1008000001c04000000a1e38b0e051132440844891220c3e44f913211224089100513044898278f22348",
      "9x37:1008000001c04000000a1e38b0e051132440844891220c3e44f913211224089110513044898278f22348"
    ],
    "d:4": [
      "9x6:0862928bf08208"
    ],
    "d:6": [
      "9x6:39083e8e187270"
    ],
    "d:9": [
      "9x6:72286185f00270"
    ]
  }
}
for _threshold,_labels in _ADENA_06321.items():
    for _label,_variants in _labels.items():
        _group=ADENA_SMALL_GLYPHS[int(_threshold)]
        _group[_label]=_group.get(_label,())+tuple(_variants)


# 0.63.22 final evidence, rows 03,07,14. Visually checked 57,48,47.
# In particular the 48 row's OCR reported 46/45/46. Do not train on OCR.
_ADENA_06322 = {
  "180": {
    "w:You": [
      "9x20:86000440006871128c9130851108511085110c931078f0",
      "9x20:86000440006879128c9110851108511085110c931078d0"
    ],
    "w:have": [
      "9x25:8000004000002c3909d102499883248c4c927e24462112231888d18780",
      "9x25:8000004000002c3909d102499883248c4c927e24462112231888f18780",
      "9x25:8000004000003c3909d102499883248c4c927e24462112231888d18780"
    ],
    "w:earned": [
      "9x37:0000000008000000005c38ab0e1f902444c99883222448fcc9113e46044889023822444c1178d2223c78",
      "9x37:0000000008000000005c38ab0e1f902444c99883222448fcc9113e46044889023822444c1178f2223c78"
    ],
    "d:5": [
      "9x5:fc21e18422f0"
    ],
    "d:7": [
      "9x6:fc108210421840",
      "9x6:fc108210c21840"
    ],
    "w:Adena.": [
      "9x37:1008000001c04000000a1e38b0e051132440844891220c3e44f913211224089110513044898278f22348",
      "9x37:1008000001c04000000a1e38b0e051932440844891220c3e44f913211224089110513044898278f22348",
      "9x37:1008000001c04000000a1e38f1e0519324c0844891220c3e44f913211224089118513044898278f22348"
    ],
    "d:4": [
      "9x6:0862928bf08208",
      "9x6:1862928bf08208"
    ],
    "d:8": [
      "9x5:74e3a74e3370"
    ]
  },
  "195": {
    "w:You": [
      "9x20:82000440004871128c9110851108511085110c911070d0",
      "9x20:82000440006871128c9110851108511085110c911070d0"
    ],
    "w:have": [
      "9x25:8000004000002c3909d102491881248c4c927e24462112231088d18780",
      "9x25:8000004000002c3909d102491883248c4c927e24462112231088d18780"
    ],
    "w:earned": [
      "9x37:0000000008000000005c38ab0e1f102444891881222448fcc9113e4604488902302244481178d2223c78",
      "9x37:0000000008000000005c38ab0e1f102444c91881222448fcc9113e46044889023022444c1178d2223c78",
      "9x37:0000000008000000005c38ab0e1f902444891881222448fcc9113e4604488902302244481178d2223c78"
    ],
    "d:5": [
      "9x5:fc21e18422e0"
    ],
    "d:7": [
      "9x6:fc108210421840"
    ],
    "w:Adena.": [
      "9x37:1008000000c04000000a1e38b0e05112244080489122043e44f913211224089100512044898268f22348",
      "9x37:1008000000c04000000a1e38b0e05113244080489122043e44f913211224089100512044898278f22348",
      "9x37:1008000001c04000000a1e38b0e05113244084489122043e44f913211224089110512044898278f22348"
    ],
    "d:4": [
      "9x6:0862928bf08208"
    ],
    "d:8": [
      "9x5:7463a7463370"
    ]
  }
}
for _threshold,_labels in _ADENA_06322.items():
    for _label,_variants in _labels.items():
        _group=ADENA_SMALL_GLYPHS[int(_threshold)]
        _group[_label]=_group.get(_label,())+tuple(_variants)


# Visually verified 0.63.23 rows 03/04/06/07/08/10/12/13/15.
# 39 per-threshold word/digit signatures; never use OCR values as labels.
_ADENA_06323 = 'eNrNVMtu3DAM/BefFwVJ0dJIt35GUeTgyDJySoEAfQBB/r20bG3a3XWyu2mQ+iAYFDniY4aPHYO69Nj9TF++fe/S1y7+EkoQIlKdDwRmQY7MhP6vo9oCjdTtDqP8JVH+rLfcVtR1b70ahY2o+GqGNzvr5t3wo6zt7BNo/rSekl2kODKJxgg4UWTNUUIRVS+WlDgGMDICVrAyPNyXcYFzIVH70H767DDcUuEpGq4aHs/QYv+Y8pyuK+qtBsAcHKQ6MVuV5uRyQK31H2NPV2DHS/O2Bo0JS2/6FNQ7zAeHZXyLaWim6u0Xb59sEnAFxVotq/+BEcsAPo/lfvi0HwC3EjivU6WBi4NVQsYFm6mag8K4IpStBJ2iWefZ2kW08J7dXFWE1DY53Tfprdj8Vmx9x7z1Y/I+xs4rcUKjwpRNx8KkwtBGhWbMi7FGxBYRROAZ/WSabszSdknwEgW3k8XT+hYvl5qkSP0mi3radRz7ExuYDrYiLtvAZ+3t8zeVSZ5Pbiq6elNxVTwW6C3FU1U8nhXvX1T8lrx7QzqSd7+ObVvedEw3raT6Q4J6Wiay0s1vUZlOUvm/wd5LcEsmdCwTfUeZPP0GzO72Bg=='
for _threshold,_labels in json.loads(zlib.decompress(base64.b64decode(_ADENA_06323))).items():
    for _label,_variants in _labels.items():
        _group=ADENA_SMALL_GLYPHS[int(_threshold)]
        _group[_label]=_group.get(_label,())+tuple(_variants)


def adena_word_layouts(mask):
    """Try both observed word boundaries; never split by guessed amounts."""
    layouts=[]
    for gap in (5,4):
        words=parts(mask,gap)
        if len(words)==5 and all(4<=b-c<=9 for (_,c),(b,_) in zip(words,words[1:])) and words not in layouts:
            layouts.append(words)
    return layouts

# Visually confirmed 387 Adena, 0.63.56 final bundle row 06.
# Threshold-specific native word and digit shapes, never OCR substitutions.
ADENA_06356={
180:{
'w:You':'9x20:86000440004871128c9110851108511085110c911070d0',
'w:have':'9x25:8000004000002c3909d102499883248c4c927e24462112231888d18780',
'w:obtained':'9x46:01040080000404100000001716f38961c3f24d01244c9185140c91224614519244f9185144491204724911244c1171e334911e3c',
'd:3':'9x5:f042618423f0','d:8':'9x5:746387463170','d:7':'9x6:fc108210421840',
'w:Adena.':'9x37:1008000001c04000000a1e38b0e051132440844891220c3e44f913211224089100513044898278f22348',
},
195:{
'w:You':'9x20:80000440004871128c9110851108511085110c911070d0',
'w:have':'9x25:8000004000002c3909d102491881248c4c927e24462112231088d18780',
'w:obtained':'9x46:01040080000404100000001716f38961c3e2450124489185140491224614519244f918514449120472491124481171e334911e34',
'd:3':'9x5:7042600422f0','d:8':'9x5:746387463170','d:7':'9x6:fc108210420840',
'w:Adena.':'9x37:1008000000c04000000a1e38b0e04112244080489122043e44f913211224089100512044898268f22348',
}}

# 0.63.57 row 09, visually confirmed 185 Adena. Exact word variants only.
ADENA_06357={
180:{'w:Adena.':'9x37:1008000001c04000000a1e38f0e051932440844891220c3e44f913a11224089110513044998278f223c8'},
195:{'w:obtained':'9x46:1040080000404100000001716f38961c3e2450124489185140491224614519244f918514449120472491124481171e334911e3c',
     'w:Adena.':'9x37:1008000001c04000000a1e38b0e051932440804891220c3e44f913211224089100513044898278f223c8'},
}

# 0.63.64 completed bundle rows 01/04/07: individually reviewed digits
# in 182, 138 and 208. Exact nine-row variants only. Reserved fields,
# whole amounts and context words are excluded. Keep all old vetoes.
ADENA_06364_DIGITS={
    180:(('0','9x5:74a318c63270'),('1','9x4:2e222222f0'),
         ('2','9x5:7042111198f8'),('2','9x5:70c2111998f8'),
         ('3','9x5:f042618423f0'),('8','9x5:7463a7463170'),
         ('8','9x5:7463a7463370')),
    195:(('0','9x5:74a318c63270'),('1','9x4:2e222222f0'),
         ('2','9x5:7042111198f8'),('3','9x5:7042608423f0'),
         ('8','9x5:746387463170')),
}


@lru_cache(maxsize=2)
def small_adena_library(threshold):
    data=merge_small_library('adena',threshold,ADENA_SMALL_GLYPHS)
    for label,encoded in (*ADENA_06356.get(threshold,{}).items(),
                          *ADENA_06357.get(threshold,{}).items()):
        shape,bits=encoded.split(':');sig=(shape,int(bits,16))
        competing={key for key,values in data.items() if sig in values}
        if competing<={label}:data.setdefault(label,set()).add(sig)
    # Check against the complete merged vocabulary and against every
    # other proposed label before adding anything. Never resolve an
    # existing ambiguity in favour of a newly reviewed digit.
    proposals={}
    for digit,encoded in ADENA_06364_DIGITS.get(threshold,()):
        shape,bits=encoded.split(':');sig=(shape,int(bits,16))
        proposals.setdefault(sig,set()).add('d:'+digit)
    for sig,labels in proposals.items():
        competing={key for key,values in data.items() if sig in values}
        if len(labels)==1 and competing<=labels:
            data.setdefault(next(iter(labels)),set()).add(sig)
    return data

def recognise_small_adena_mask(mask,threshold):
    import numpy as np
    if mask.ndim!=2 or not 11<=mask.shape[0]<=40 or mask.shape[1]<30:return small_reject('adena','unsupported_geometry')
    if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return small_reject('adena','edge_pixels')
    ys=np.flatnonzero(mask.any(1))
    if not len(ys) or int(ys[-1]-ys[0])+1!=9:return small_reject('adena','glyph_height')
    layouts=adena_word_layouts(mask)
    if not layouts:return small_reject('adena','word_spacing')
    # Distinct layouts with five words are impossible for these nested
    # gap thresholds, but do not select one if this changes.
    if len(layouts)!=1:return small_reject('adena','word_spacing')
    words=layouts[0]
    data=small_adena_library(threshold)
    for label,(a,b) in zip(('You','have',None,None,'Adena.'),words):
        if label and signature(mask[:,a:b]) not in data.get('w:'+label,()):return small_reject('adena','unknown_word')
    a,b=words[2];sig=signature(mask[:,a:b])
    if not any(sig in data.get('w:'+label,()) for label in ('earned','obtained')):return small_reject('adena','unknown_word')
    a,b=words[3];word=mask[:,a:b];digits=parts(word,1)
    if not 1<=len(digits)<=7 or any(not 1<=b-c<=4 for (_,c),(b,_) in zip(digits,digits[1:])):return small_reject('adena','digit_spacing')
    text=''
    for left,right in digits:
        sig=signature(word[:,left:right])
        if sig is None or not sig[0].startswith('9x'):return small_reject('adena','digit_height')
        choices=[d for d in '0123456789' if sig in data.get('d:'+d,())]
        if len(choices)!=1:return small_reject('adena','unknown_digit' if not choices else 'ambiguous_digit')
        text+=choices[0]
    return (int(text),) if text and text[0]!='0' else None

def recognise_small_adena(row):
    reads=[recognise_small_adena_mask(colour_mask(row,'adena',t),t) for t in THRESHOLDS['adena']]
    if reads[0] is not None and reads[1] is not None and reads[0]!=reads[1]:
        from experimental_tahoma import active,count
        if active():count('small_adena_threshold_conflict')
    return reads[0] if reads[0] is not None and reads[0]==reads[1] else None

def paired_word_match(sigs,labels,libraries):
    """Accept exact wording or a tiny same-size change anchored by the
    other threshold's exact word. Never approximate a numerical glyph."""
    def near(sig,variants):
        if sig is None:return False
        h,w=map(int,sig[0].split('x'))
        # No tolerance for short tokens, including XP, SP and punctuation.
        limit=2 if w>=25 else 1 if w>=19 else 0
        return any(sig[0]==shape and (sig[1]^bits).bit_count()<=limit for shape,bits in variants)
    candidates=[]
    for label in labels:
        key='w:'+label
        exact=[sig in data.get(key,()) for sig,data in zip(sigs,libraries)]
        if not any(exact):continue
        if not all(near(sig,data.get(key,())) for sig,data in zip(sigs,libraries)):continue
        # Reject a plausible competing word or any numeric label.
        if any(near(sig,variants) for sig,data in zip(sigs,libraries)
               for other,variants in data.items() if other!=key):continue
        candidates.append(label)
    return candidates[0] if len(candidates)==1 else None

def paired_small_reward(row,kind,*,_mask_for=None):
    """Cross-threshold word verification; exact, independent digit reads."""
    import numpy as np
    if not (14 if kind=='xp' else 11)<=row.shape[0]<=40:return None
    masks=[colour_mask(row,kind,t) if _mask_for is None else _mask_for(t) for t in THRESHOLDS[kind]]
    if kind=='adena':
        layouts=[adena_word_layouts(m) for m in masks]
        if any(len(x)!=1 for x in layouts):return None
        groups=[x[0] for x in layouts]
    else:groups=[parts(m,5) for m in masks]
    pattern=PATTERNS['xp'] if kind=='xp' else ('You','have',('earned','obtained'),None,'Adena.')
    if groups[0]!=groups[1] or len(groups[0])!=len(pattern):return None
    words=groups[0]
    if any(not (4 if kind=='adena' else 5)<=b-c<=9 for (_,c),(b,_) in zip(words,words[1:])):return None
    for mask in masks:
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1!=(12 if kind=='xp' else 9):return None
    library_for=small_xp_library if kind=='xp' else small_adena_library
    libraries=[library_for(t) for t in THRESHOLDS[kind]]
    values=[];adapted=False
    for label,(a,b) in zip(pattern,words):
        if label is not None:
            labels=label if isinstance(label,tuple) else (label,)
            sigs=[signature(m[:,a:b]) for m in masks]
            matched=paired_word_match(sigs,labels,libraries)
            if matched is None:return None
            adapted|=not all(sig in data.get('w:'+matched,()) for sig,data in zip(sigs,libraries))
            continue
        digits=[parts(m[:,a:b],1) for m in masks]
        if digits[0]!=digits[1] or not 1<=len(digits[0])<=7:return None
        if any(not 1<=b2-c<=4 for (_,c),(b2,_) in zip(digits[0],digits[0][1:])):return None
        text=''
        for left,right in digits[0]:
            sigs=[signature(m[:,a+left:a+right]) for m in masks]
            if any(sig is None or not sig[0].startswith('9x') for sig in sigs):return None
            choices=[[d for d in '0123456789' if sig in data.get('d:'+d,())] for sig,data in zip(sigs,libraries)]
            if len(choices[0])!=1 or choices[0]!=choices[1]:return None
            text+=choices[0][0]
        if len(text)>1 and text.startswith('0'):return None
        values.append(int(text))
    if not adapted or not values or values[0]<=0:return None
    return tuple(values)

def recognise(row,kind,*,allow_paired=True,allow_observed_adena=False,_mask_for=None):
    if kind not in THRESHOLDS or getattr(row,'ndim',None)!=3 or row.shape[2]!=3:return None
    # Alignment pitch is padding, not glyph size. Keep the established
    # 16/18-pixel legacy readers; the strict glyph paths validate complete
    # text height, edges, spacing and exact digits independently.
    if not 11<=row.shape[0]<=40:return None
    # These immutable masks belong to this invocation only. Full-mask,
    # legacy-word, strict and paired readers all see the same threshold
    # pixels. Preserve lazy high-threshold work in the exact XP reader.
    mask_for=reward_mask_reader(row,kind,_make=colour_mask) if _mask_for is None else _mask_for
    exact=recognise_adena16(row,_mask_for=mask_for) if kind=='adena' else recognise_xp16(row,_mask_for=mask_for)
    if exact is not None:return exact
    # Keep the original priority at 16px, but use the exact legacy word
    # library at other complete heights instead of discarding it.
    results=[] if row.shape[0]==16 else [recognise_mask(mask_for(t),kind,t) for t in THRESHOLDS[kind]]
    if results and results[0] is not None and results[0]==results[1]:return results[0]
    if len({v for v in results if v is not None})>1:return None
    reader=recognise_small_xp_mask if kind=='xp' else recognise_small_adena_mask
    strict=[reader(mask_for(t),t) for t in THRESHOLDS[kind]]
    known=[v for v in results+strict if v is not None]
    if len(set(known))>1:
        from experimental_tahoma import active,count
        if active():count('small_'+kind+'_threshold_conflict')
        return None
    if strict[0] is not None and strict[0]==strict[1]:return strict[0]
    if not allow_paired:return None
    candidate=paired_small_reward(row,kind,_mask_for=mask_for)
    if candidate is not None:
        if not all(v==candidate for v in known):return None
        from experimental_tahoma import active,count
        if active():count('small_'+kind+'_paired_word_recovery')
        return candidate
    if kind=='adena' and allow_observed_adena:
        from observed_adena_live import recognise as observed
        candidate=observed(row,_mask_for=mask_for)
        if candidate is not None and all(v==candidate for v in known):
            from experimental_tahoma import active,count
            if active():count('small_adena_observed_pair_recovery')
            return candidate
    return None
