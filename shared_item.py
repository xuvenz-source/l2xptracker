"""Conservative complete native green/yellow loot decoding using shared native glyphs.

No catalogue or fuzzy item-name matching. The caller must verify the native
colour, opt-in and independent OCR evidence before recording anything.
"""
import re

import numpy as np

from chat_glyphs import decode_word
from chat_native import parts,green_mask_reader
from item_quantity import claim

# A deliberately narrow initial grammar. Unrecognised punctuation and
# wrapped or truncated rows remain on the existing OCR/review path.
PREFIX = re.compile(r"(?:You have|[A-Za-z][A-Za-z0-9-]{0,31} has) (?:obtained|earned) (.+)\.")
NAME = re.compile(r"[A-Za-z][A-Za-z0-9 '():.%+\-]{0,119}")


def _item_masks(row,kind):
    """Exact legacy masks, sharing one signed RGB conversion per row.

    Yield the low threshold first; an early rejection need not allocate
    the high-threshold mask. Keep the calibrated hue rules unchanged.
    """
    from paired_glyphs import THRESHOLDS
    if kind=='item' and row.dtype==np.uint8:
        read=green_mask_reader(row)
        for t in THRESHOLDS[kind]:yield read(t)
        return
    # Yellow masks use comparisons only, so captured uint8 needs no
    # signed full-row conversion. Green contrast still requires it.
    channels=row if kind=='adena' and row.dtype==np.uint8 else row.astype(np.int16)
    r,g,b=channels.transpose(2,0,1)
    if kind=='item':
        hue=(r<90)&(b<90)&(g-r>=120)&(g-b>=120)
        for t in THRESHOLDS[kind]:
            yield hue & (g>=t)
    elif kind=='adena':
        hue=b<100
        strength=np.minimum(r,g)
        for t in THRESHOLDS[kind]:
            yield hue & (strength>=t)


def item_mask_reader(row,kind):
    """Replay lazy threshold masks within one immutable captured row.

    Low-mask abstentions still avoid high-mask construction. A later
    strict/partial reader can finish the same iterator rather than repeat
    the RGB conversion and masks. No result survives the row, and a failed
    computation clears the iterator and cache before propagating.
    """
    cache=[]
    source=None
    def read():
        nonlocal source
        yield from cache
        if len(cache)==2:return
        if source is None:source=iter(_item_masks(row,kind))
        while len(cache)<2:
            try:mask=next(source)
            except StopIteration:
                source=None
                return
            except Exception:
                cache.clear();source=None
                raise
            cache.append(mask)
            if len(cache)==2:source=None
            yield mask
    return read


def item_candidate(row, kind='item'):
    """Return (canonical line, strict claim) only for complete two-mask loot."""
    return item_candidate_details(row,kind)[0]


def item_candidate_details(row,kind='item',*,_masks_for=None):
    """Candidate and fixed rejection stage; no raw names or masks in reason."""
    if kind not in ('item','adena') or getattr(row, 'ndim', None) != 3 or row.shape[2] != 3:
        return None,'geometry'
    if not 11 <= row.shape[0] <= 40 or not 30 <= row.shape[1] <= 2048:
        return None,'geometry'
    readings = []
    for mask in (_item_masks(row,kind) if _masks_for is None else _masks_for()):
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():
            return None,'edge_pixels'
        ys = np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1 not in (9,12):
            return None,'glyph_height'
        body = mask[ys[0]:ys[-1]+1]
        spans = parts(body,4)
        if not 4 <= len(spans) <= 20:
            return None,'word_count'
        if any(not 4<=b2-c<=9 for (_,c),(b2,_) in zip(spans,spans[1:])):
            return None,'word_spacing'
        words = []
        for a,b2 in spans:
            word=decode_word(body[:,a:b2])
            if word is None:
                return None,'unknown_word'
            words.append(word)
        readings.append((' '.join(words), spans, int(ys[0])))
    (low,lo,y1),(high,hi,y2) = readings
    if low != high or len(lo)!=len(hi) or y1!=y2:
        return None,'threshold_disagreement'
    if any(abs(a-c)>1 or abs(b-d)>1 for (a,b),(c,d) in zip(lo,hi)):
        return None,'word_bounds'
    if not PREFIX.fullmatch(low):
        return None,'prefix'
    status, value = claim(low)
    if status not in ('implicit','explicit') or not value:
        return None,'claim'
    if not NAME.fullmatch(value[1]) or re.search(r'\bAdena\b',value[1],re.I):
        return None,'name'
    if value[1].endswith(('.',':','-','+')):
        return None,'name'
    return (low,(status,value)),'candidate'


def partial_item_fields(row,kind,*,_layout_for=None):
    """Review-only recipient, optional leading amount and aligned name words.

    Both masks must have the same intact layout and acquisition prefix.
    Unknown name words remain None or exact anchors separated by '?'.
    No partial evidence authorizes an event. A leading number additionally
    needs same-profile paired verification.
    """
    layout=_aligned_item_layout(row,kind) if _layout_for is None else _layout_for()
    if layout is None:return None
    low,high,spans=layout
    if not 4<=len(spans)<=20:return None
    prefix=[]
    for a,b in spans[:3]:
        word=decode_word(low[:,a:b])
        if word is None or decode_word(high[:,a:b])!=word:
            return None
        prefix.append(word)
    match=re.fullmatch(r'(You have|[A-Za-z][A-Za-z0-9-]{0,31} has) (?:obtained|earned)',' '.join(prefix))
    if match is None:
        return None
    def exact_word(a,b):
        word=decode_word(low[:,a:b])
        return word if word is not None and decode_word(high[:,a:b])==word else None
    from paired_glyphs import partial_word_pattern
    first=exact_word(*spans[3])
    first_pattern=None
    if first is None:
        a,b=spans[3]
        first_pattern=partial_word_pattern(low[:,a:b],high[:,a:b],kind,terminal=len(spans)==4)
    number=None
    if first is not None and re.fullmatch(r'[1-9][0-9]{0,8}',first):
        if len(spans)<5:return None
        a,b=spans[3]
        from paired_glyphs import paired_word
        if paired_word(low[:,a:b],high[:,a:b],kind)==first:
            number=int(first)
        # The word layout is known even if the stricter number abstains.
        name_spans=spans[4:]
    elif first is not None and re.fullmatch(r"[A-Za-z]+(?:'s)?\.?",first):
        name_spans=spans[3:]
    elif first_pattern is not None:
        # An anchored alphabetic group is useful name evidence, but it
        # still cannot prove that the amount is implicit or authorize it.
        name_spans=spans[3:]
    else:
        # Cannot distinguish a damaged leading number from the first name.
        name_spans=[]
    words=[]
    for i,(a,b) in enumerate(name_spans):
        # The leading token has already been read, including abstentions.
        word=first if (a,b)==spans[3] else exact_word(a,b)
        if word is not None:
            pattern=r"[A-Za-z]+(?:'s)?\." if i==len(name_spans)-1 else r"[A-Za-z]+(?:'s)?"
            word=word.rstrip('.') if re.fullmatch(pattern,word) else None
        else:
            word=first_pattern if (a,b)==spans[3] else partial_word_pattern(low[:,a:b],high[:,a:b],kind,terminal=i==len(name_spans)-1)
        words.append(word)
    recipient='You' if match[1]=='You have' else match[1].rsplit(' ',1)[0]
    return recipient,number,tuple(words)


def partial_stack_claim(row,kind):
    """Compatibility wrapper for the verified leading amount only."""
    fields=partial_item_fields(row,kind)
    return fields[:2] if fields is not None and fields[1] is not None else None


def partial_item_conflict(fields,event):
    """Return a bounded reason; unknown or unaligned words never vote."""
    if fields is None or not event or event[0]!='item':return None
    recipient,number,words=fields
    if recipient!=event[1]:return 'recipient'
    if number is not None and number!=event[3]:return 'quantity'
    # Restrict to simple alphabetic/possessive names with the same number
    # of words. No fuzzy matching, spelling correction or inferred amount.
    if not re.fullmatch(r"[A-Za-z]+(?:'s)?(?: [A-Za-z]+(?:'s)?)*",event[2]):
        return None
    claimed=event[2].split()
    if len(words)!=len(claimed):return None
    for word,other in zip(words,claimed):
        if word is None:continue
        if '?' in word:
            left,right=word.casefold().split('?',1)
            # Unknown spans have no known character count. If the OCR word
            # is too short to align both anchors, abstain rather than guess.
            if len(other)>=len(left)+len(right) and (not other.casefold().startswith(left) or not other.casefold().endswith(right)):
                return 'character'
        elif word.casefold()!=other.casefold():
            return 'name'
    return None


def agrees(candidate,event):
    """Compare recipient, exact name and quantity; never infer a stack."""
    return bool(candidate and event and event[0]=='item'
                and candidate[1][1]==tuple(event[1:4]))


def corroborated(candidate,reads):
    """Recover a personal singular item with one exact OCR claim and blanks.

    All nonblank OCR passes must agree; explicit quantities still require
    all three full claims. Never override another recipient or malformed
    quantity. This path cannot record another player's loot by itself.
    """
    if candidate is None or len(reads)!=3:
        return None
    line,(status,value)=candidate
    if value[0]!='You':
        return None
    # Only repair the observed prefix error with a complete native earned
    # line; the independently read recipient, item and quantity must match.
    def evidence_claim(text):
        if line.startswith('You have earned '):
            text=re.sub(r'^You have examed (?=\S)', 'You have earned ',text,flags=re.I)
            # Observed in the 0.63.21 Leather Shield and Wolf Pelt rows.
            # Only a complete personal singular earned pixel candidate can
            # corroborate these prefix typos. Never rewrite an item name,
            # amount or recipient, and never relax the explicit stack gate.
            if status=='implicit':
                text=re.sub(r'^You hase earned (?=\S)', 'You have earned ',text,flags=re.I)
                text=re.sub(r'^You have exarned (?=\S)', 'You have earned ',text,flags=re.I)
        return claim(text)
    observed=[evidence_claim(text) for text in reads if text.strip()]
    if not observed or any(c!=(status,value) for c in observed):
        return None
    if status=='explicit' and len(observed)!=3:
        return None
    return line


# Observed character-level OCR substitutions from 0.63.21, not an
# item-name dictionary. Only a verified native initial W can authorize
# them. In particular, a second unrelated error (Volt for Wolf) is not
# a supported substitution.
INITIAL_W_OCR = ('Vi', 'VWi', 'Y')


def corroborated_spelling(candidate,reads):
    """Bounded recovery of a personal singular item with a native spelling.

    All three OCR passes must retain the acquisition verb, recipient,
    word count, and implicit quantity. Require unchanged context words,
    the same one affected word, and at least two distinct spellings.
    No edit distance, guessed quantities, dictionary or whole-name aliases.
    """
    if candidate is None or len(reads)!=3:
        return None
    line,(status,value)=candidate
    if status!='implicit' or value[0]!='You' or value[2]!=1:
        return None
    native=re.fullmatch(r'You have (earned|obtained) ([A-Za-z]+(?: [A-Za-z]+)+)\.',line)
    if native is None or native[2]!=value[1]:
        return None
    verb, name=native.groups()
    words=name.split()
    observed=set()
    affected=set()
    for raw in reads:
        text=re.sub(r'\s+',' ',raw).strip(' .,;:|')
        # Repair only the witnessed personal prefix OCR forms, and insist
        # on the same acquisition verb (including its witnessed typos).
        text=re.sub(r'^You (?:haye|heave|hase) ','You have ',text,flags=re.I)
        if verb=='earned':
            text=re.sub(r'^You have (?:examed|exarned|eamed) ','You have earned ',text,flags=re.I)
        match=re.fullmatch(r'You have '+verb+r' ([A-Za-z]+(?: [A-Za-z]+)+)',text)
        if match is None or claim(text)!=('implicit',('You',match[1],1)):
            return None
        read_words=match[1].split()
        if len(read_words)!=len(words):
            return None
        observed.add(match[1])
        changes=[i for i,(a,b) in enumerate(zip(words,read_words)) if a!=b]
        if not changes:
            continue
        if len(changes)!=1:
            return None
        i=changes[0]
        if not words[i].startswith('W') or len(words[i])<3:
            return None
        if read_words[i] not in {alias+words[i][1:] for alias in INITIAL_W_OCR}:
            return None
        affected.add(i)
    if len(affected)!=1 or len(observed)<2:
        return None
    return line


def strict_item_candidate(row,kind,candidate,*,_layout_for=None):
    """Shadow-only verification of an existing complete native candidate.

    Restrict the pilot to alphabetic/possessive personal singular acquisitions.
    Explicit stacks and party loot remain on existing verification paths.
    A native candidate is not sufficient without same-profile paired
    segmentation. Require identical word bounds and baseline at both
    thresholds, not merely matching spellings.
    """
    line=_singular_line(kind,candidate)
    return _strict_line(row,kind,line,_layout_for=_layout_for) if line is not None else None


def _singular_line(kind,candidate):
    if candidate is None or kind not in ('item','adena'):
        return None
    line,(status,value)=candidate
    if status!='implicit' or value[0]!='You' or value[2]!=1:
        return None
    if not re.fullmatch(r"You have (?:earned|obtained) [A-Za-z]+(?:'s)?(?: [A-Za-z]+(?:'s)?)*\.",line):
        return None
    if claim(line)!=(status,value) or re.search(r'\bAdena\b',value[1],re.I):
        return None
    return line


def _leading_stack(kind,candidate):
    """Validate only the witnessed C1 leading quantity grammar."""
    if candidate is None or kind not in ('item','adena'):
        return None
    line,(status,value)=candidate
    if status!='explicit' or value[0]!='You' or not 2<=value[2]<=999999999:
        return None
    if not re.fullmatch(r'You have (?:earned|obtained) [1-9][0-9]{0,8} [A-Za-z]+(?: [A-Za-z]+)*\.',line):
        return None
    if claim(line)!=(status,value) or re.search(r'\bAdena\b',value[1],re.I):
        return None
    return line


def paired_personal_stack_details(row,kind,*,_name_reader=None,_layout_for=None):
    """Comparison-only complete personal leading-stack recognition.

    Unlike the pooled candidate reader this uses exact same-profile paired
    segmentation throughout. It is intentionally restricted to yellow
    personal acquisitions and cannot authorize an event. Require identical
    intact layout, the full acquisition grammar and every word.
    """
    if kind!='adena':return None,'profile'
    layout=_aligned_item_layout(row,kind) if _layout_for is None else _layout_for()
    if layout is None:return None,'layout'
    low,high,spans=layout
    if not 5<=len(spans)<=20:return None,'word_count'
    from paired_glyphs import paired_word_details
    # Context and quantity always retain the original strict decoder.
    # An explicit research reader may compare item-name words only.
    words=[]
    for i,(a,b) in enumerate(spans):
        reader=paired_word_details if i<4 or _name_reader is None else _name_reader
        value,reason=reader(low[:,a:b],high[:,a:b],kind)
        role='prefix' if i<3 else 'number' if i==3 else 'name'
        if value is None:return None,role+'_'+reason
        if i<3 and value not in (('You',),('have',),('earned','obtained'))[i]:
            return None,'prefix_grammar'
        if i==3 and not re.fullmatch(r'[1-9][0-9]{0,8}',value):
            return None,'number_grammar'
        if i>=4 and not re.fullmatch(r'[A-Za-z]+\.' if i==len(spans)-1 else r'[A-Za-z]+',value):
            return None,'name_grammar'
        words.append(value)
    line=' '.join(words)
    candidate=(line,claim(line))
    if candidate[1][0]!='explicit' or candidate[1][1] is None:return None,'claim'
    if _leading_stack(kind,candidate)!=line:return None,'claim'
    return candidate,'candidate'


def strict_stack_candidate(row,kind,candidate):
    """Comparison-only complete leading-quantity stack verification."""
    line=_leading_stack(kind,candidate)
    return _strict_line(row,kind,line) if line is not None else None


def strict_stack_number(row,kind,candidate):
    """Comparison-only verification of the explicit numeric field alone.

    A complete pooled candidate supplies the sentence and token position;
    require exact same-colour paired segmentation of its numeric token.
    This does not verify the rest of the item or authorize any quantity.
    """
    return strict_stack_checks(row,kind,candidate)[1]


def strict_stack_checks(row,kind,candidate,*,_layout_for=None):
    """Return (full line, quantity) in one comparison-only pass.

    A caller's candidate is not proof of the identity of this image.
    Rebind every word to the current masks using the exact pooled reader
    before examining the amount. This also rejects a stale candidate for
    a clipped prefix, different item, or different recipient. The pooled
    word cache avoids repeating segmentation for unchanged masks.
    """
    line=_leading_stack(kind,candidate)
    if line is None:return None,None
    layout=_strict_layout(row,kind,line,_layout_for=_layout_for)
    if layout is None:return None,None
    low,high,spans,words=layout
    from paired_glyphs import paired_word
    for (a,b),word in zip(spans,words):
        if decode_word(low[:,a:b])!=word or decode_word(high[:,a:b])!=word:
            return None,None
    # The number is independently reportable even when another word
    # fails. Verify it first, then stop full-line work at the first
    # failed word instead of segmenting every remaining token.
    a,b=spans[3]
    reading=paired_word(low[:,a:b],high[:,a:b],kind)
    if reading!=words[3]:return None,None
    number=int(reading)
    for i,((a,b),word) in enumerate(zip(spans,words)):
        if i!=3 and paired_word(low[:,a:b],high[:,a:b],kind)!=word:
            return None,number
    return line,number


def _item_layout_details(row,kind,*,_masks_for=None):
    """Shared strict geometry and fixed reason; no grammar or quantity vote."""
    if kind not in ('item','adena') or getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or not 11<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048:
        return None,'geometry'
    masks=[]
    for mask in (_item_masks(row,kind) if _masks_for is None else _masks_for()):
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None,'edge_pixels'
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1 not in (9,12):return None,'glyph_height'
        masks.append((int(ys[0]),mask[ys[0]:ys[-1]+1]))
    (y1,low),(y2,high)=masks
    if y1!=y2 or low.shape!=high.shape or np.any(high & ~low):return None,'threshold_geometry'
    spans=parts(low,4)
    if spans!=parts(high,4):return None,'word_bounds'
    if any(not 4<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):return None,'word_spacing'
    return (low,high,spans),'layout_verified'


def _aligned_item_layout(row,kind,*,_masks_for=None):
    """Compatibility entry point; acceptance and lazy mask order unchanged."""
    return _item_layout_details(row,kind,_masks_for=_masks_for)[0]


def item_layout_reader(row,kind,*,_masks_for=None):
    """Lazy strict geometry, scoped to one synchronous immutable row.

    Cache a successful calculation or an ordinary geometry abstention,
    never an exception. No pooled candidate, grammar or quantity is cached.
    """
    ready=False
    layout=None
    def read():
        nonlocal ready,layout
        if not ready:
            layout=(_aligned_item_layout(row,kind) if _masks_for is None else
                    _aligned_item_layout(row,kind,_masks_for=_masks_for))
            ready=True
        return layout
    return read


def _strict_layout(row,kind,line,*,_layout_for=None):
    layout=_aligned_item_layout(row,kind) if _layout_for is None else _layout_for()
    if layout is None:return None
    low,high,spans=layout
    words=line.split()
    if len(spans)!=len(words):return None
    return low,high,spans,words


def partial_adena_pattern(row,*,_layout_for=None):
    """Compare partial native digits only in a verified personal cash row.

    All context words must match at both thresholds with identical layout.
    No partial amount can be recorded, even if its anchors match OCR.
    """
    layout=_strict_layout(row,'adena','You have earned 1 Adena.',_layout_for=_layout_for)
    if layout is None:return None
    low,high,spans,_=layout
    context=[]
    for i in (0,1,2,4):
        a,b=spans[i]
        word=decode_word(low[:,a:b])
        if word is None or decode_word(high[:,a:b])!=word:return None
        context.append(word)
    if context not in (['You','have','earned','Adena.'],['You','have','obtained','Adena.']):
        return None
    a,b=spans[3]
    from paired_glyphs import partial_word_pattern
    return partial_word_pattern(low[:,a:b],high[:,a:b],'adena',digits=True)


def partial_amount_conflict(pattern,value):
    """Compare only aligned digit anchors, without inferring length."""
    if not pattern or not re.fullmatch(r'[0-9]*\?[0-9]*',pattern):return False
    left,right=pattern.split('?')
    if not left and not right:return False
    text=str(value)
    return len(text)>=len(left)+len(right) and (not text.startswith(left) or not text.endswith(right))


def _strict_line(row,kind,line,*,_layout_for=None):
    layout=_strict_layout(row,kind,line,_layout_for=_layout_for)
    if layout is None:return None
    low,high,spans,words=layout
    from paired_glyphs import paired_word
    for (a,b),word in zip(spans,words):
        if paired_word(low[:,a:b],high[:,a:b],kind)!=word:return None
    return line


def shadow_ocr_outcome(candidate,reads):
    """Classify OCR support for a complete native candidate; never authorize.

    Return a fixed, mutually exclusive diagnostic label. A conflicting
    recipient or amount outranks a spelling error. Missing/invalid text
    cannot establish agreement, and two thresholds of one image are not
    independent ground truth.
    """
    if candidate is None:
        return 'unavailable'
    line,(status,value)=candidate
    recipient,name,quantity=value
    categories=set()
    for text in reads:
        if not text.strip():
            categories.add('unreadable')
            continue
        # Cash claims are not item claims, even on the same yellow hue.
        normalized=re.sub(r'\s+',' ',text).strip(' .,;:|')
        if re.search(r'\bAdena\b',normalized,re.I):
            categories.add('currency')
            continue
        state,observed=claim(text)
        if state=='invalid':
            categories.add('malformed_quantity')
        elif observed is None:
            categories.add('unreadable')
        elif observed[0]!=recipient:
            categories.add('recipient')
        elif observed[2]!=quantity or state!=status:
            categories.add('quantity')
        elif observed[1]!=name:
            categories.add('name')
        else:
            categories.add('agree')
    for category in ('currency','recipient','malformed_quantity','quantity','name'):
        if category in categories:
            return category
    if not categories or categories=={'unreadable'}:
        return 'unreadable'
    if 'unreadable' in categories or len(reads)<(3 if status=='explicit' else 2):
        return 'incomplete'
    return 'agree'


def shadow_number_outcome(candidate,reads):
    """Compare quantity/recipient claims without treating name errors as amounts."""
    _,(status,value)=candidate
    claims=[claim(text) for text in reads]
    if any(state=='invalid' or (observed is not None and
           (state!=status or observed[0]!=value[0] or observed[2]!=value[2]))
           for state,observed in claims):
        return 'conflict'
    if len(claims)!=3 or any(observed is None for _,observed in claims):
        return 'incomplete'
    return 'agree'


def shadow_stack_corroboration(candidate,strict_line,reads):
    """Bounded diagnostic of a possible full native/three-text stack gate.

    Never returns a line or event. Only a fully verified personal leading
    stack is eligible. Repair witnessed prefix variants for comparison,
    never an amount, name or recipient. Require the same acquisition verb
    and all three exact full claims; a majority is not sufficient.
    """
    line=_leading_stack('adena',candidate)
    if line is None or strict_line!=line:return 'native_unverified'
    if len(reads)!=3:return 'incomplete'
    match=re.fullmatch(r'You have (earned|obtained) (.+)\.',line)
    if match is None:return 'native_unverified'
    verb=match[1]
    expected=candidate[1]
    states=set()
    for raw in reads:
        text=re.sub(r'\s+',' ',raw).strip(' .,;:|')
        if re.search(r'\bAdena\b',text,re.I):states.add('currency');continue
        text=re.sub(r'^You (?:haye|heave|hase) (?=(?:earned|obtained) )','You have ',text,flags=re.I)
        status,value=claim(text)
        if status=='invalid':states.add('malformed_quantity');continue
        if value is None:states.add('incomplete');continue
        if value[0]!=expected[1][0]:states.add('recipient');continue
        if status!='explicit' or value[2]!=expected[1][2]:states.add('quantity');continue
        if value[1]!=expected[1][1]:states.add('name');continue
        if not re.fullmatch(r'You have '+verb+r' [1-9][0-9]{0,8} .+',text,re.I):
            states.add('prefix');continue
        states.add('agree')
    for reason in ('currency','recipient','malformed_quantity','quantity','name','prefix','incomplete'):
        if reason in states:return reason
    return 'agree' if states=={'agree'} else 'incomplete'


def yellow_stack_reader(row,*,_layout_for=None):
    """One lazy paired decode per immutable row, including abstentions.

    Shared only by recovery and manual review during this row's fallback.
    Never cache exceptions or reuse results across different captures.
    """
    ready=False
    candidate=None
    def read():
        nonlocal ready,candidate
        if not ready:
            candidate,_=(paired_personal_stack_details(row,'adena') if _layout_for is None else
                         paired_personal_stack_details(row,'adena',_layout_for=_layout_for))
            ready=True
        return candidate
    return read


def recover_strict_yellow_stack(row,reads,pooled=None,strict_line=None,*,_paired_for=None):
    """Recover only a full strict personal yellow stack with three exact claims.

    A known pooled conflict is a veto, even if the paired line is complete.
    Attempt native decoding only when all three OCR claims agree on every
    field after witnessed personal prefix normalization. This keeps the
    added work off the common conflicting/unreadable review path.
    """
    if len(reads)!=3:return None
    normalized=[re.sub(r'^You (?:haye|heave|hase) (?=(?:earned|obtained) )',
                       'You have ',text.strip(),flags=re.I) for text in reads]
    claims=[claim(text) for text in normalized]
    if any(state!='explicit' or value is None for state,value in claims):return None
    if not all(c==claims[0] for c in claims):return None
    status,value=claims[0]
    if value[0]!='You' or value[2]<2:return None
    if pooled is not None and pooled[1]!=claims[0]:return None
    if strict_line is not None:
        candidate=pooled
    else:
        candidate=(yellow_stack_reader(row) if _paired_for is None else _paired_for)()
        if candidate is None:return None
        if pooled is not None and candidate!=pooled:return None
        strict_line=candidate[0]
    if shadow_stack_corroboration(candidate,strict_line,reads)!='agree':return None
    return strict_line


def strict_yellow_review_hint(row,reads,*,_paired_for=None):
    """Complete native stack suggestion for manual review, never approval.

    Avoid further pixel work on non-item, currency or entirely unreadable
    rows. One actual leading personal stack claim is enough to justify
    checking the image, not enough to accept its quantity or name.
    """
    if not reads:return None
    claims=[claim(text) for text in reads]
    if not any(state=='explicit' and value is not None and value[0]=='You'
               for state,value in claims):return None
    if any(re.search(r'\bAdena\b',text,re.I) for text in reads):return None
    candidate=(yellow_stack_reader(row) if _paired_for is None else _paired_for)()
    return None if candidate is None else candidate[0]


def shadow_prefix_number_outcome(candidate,reads):
    """Diagnostic-only quantity comparison through witnessed prefix typos.

    The 0.63.46 yellow stack samples contain haye/heave/hase even when
    the number is visible. Treat those variants as personal context only
    for this audit; do not supply corrected strings to live parsing.
    Every name, amount, currency word and conflicting recipient remains
    untouched. No candidate or OCR claim receives recognition authority.
    """
    if candidate is None or candidate[1][0]!='explicit' or candidate[1][1][0]!='You':
        return 'unavailable'
    normalized=[re.sub(r'^You (?:haye|heave|hase) (?=(?:obtained|earned) )',
                       'You have ',text.strip(),flags=re.I) for text in reads]
    return shadow_number_outcome(candidate,normalized)


def corroborated_apostrophe(candidate,reads):
    """Recover one missing possessive apostrophe, never a different name.

    Require a complete native candidate with a single internal 's, three
    nonblank personal singular OCR claims, at least one exact spelling,
    and all remaining characters and the acquisition verb unchanged.
    No correction of an invented apostrophe, stack, or other recipient.
    """
    if candidate is None or len(reads)!=3:return None
    line,(status,value)=candidate
    if status!='implicit' or value[0]!='You' or value[2]!=1:return None
    m=re.fullmatch(r"You have (earned|obtained) ([A-Za-z]+(?: [A-Za-z]+)*'s(?: [A-Za-z]+)+)\.",line)
    if m is None or m[2]!=value[1] or claim(line)!=(status,value):return None
    verb,name=m.groups()
    missing=name.replace("'","")
    seen=set()
    for raw in reads:
        text=re.sub(r'\s+',' ',raw).strip(' .,;:|')
        found=re.fullmatch(r'You have '+verb+r' (.+)',text)
        if found is None or found[1] not in (name,missing):return None
        if claim(text)!=('implicit',('You',found[1],1)):return None
        seen.add(found[1])
    return line if seen=={name,missing} else None


def strict_failure_reason(row,kind,candidate,*,_layout_for=None):
    """Explain a full strict-shadow abstention using bounded categories.

    Called only for an existing pooled candidate that failed strict
    verification. Reuse cached paired-word results; never authorize
    recognition, export a word, or change the candidate. Report the first
    blocking stage, not every possible defect in a sentence.
    """
    if candidate is None:return 'no_candidate'
    explicit=candidate[1][0]=='explicit'
    line=_leading_stack(kind,candidate) if explicit else _singular_line(kind,candidate)
    if line is None:return 'grammar'
    layout=_strict_layout(row,kind,line,_layout_for=_layout_for)
    if layout is None:return 'layout'
    low,high,spans,words=layout
    from paired_glyphs import paired_word_details
    for i,((a,b),word) in enumerate(zip(spans,words)):
        role='prefix' if i<3 else 'number' if explicit and i==3 else 'name'
        if explicit and (decode_word(low[:,a:b])!=word or decode_word(high[:,a:b])!=word):
            return role+'_pooled_conflict'
        observed,reason=paired_word_details(low[:,a:b],high[:,a:b],kind)
        if observed!=word:
            return role+'_'+('spelling_conflict' if observed is not None else reason)
    return 'unexplained'
