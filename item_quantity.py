"""Independent text quantity verification for configured loot OCR.

C1 0.63.19 evidence validates the leading quantity format (3 Animal Bone).
Parenthesised and x-suffix formats remain provisional. Require three independently
preprocessed full OCR readings and strict positive integer syntax; this
is a text consensus gate, not proof of a pixel-verified quantity.
"""
import re
from experimental_tahoma import active,count

PREFIX=re.compile(r'(You have|[\w\-]+ has) (?:obtained|earned|eamed) (.+)',re.I)
NUMBER=r'(?:[1-9][0-9]{0,8}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,2})'
FORMATS=((re.compile(r'('+NUMBER+r') (.+)'),False),
         (re.compile(r'(.+?)\s*\(\s*(?:x\s*)?('+NUMBER+r')\s*\)',re.I),True),
         (re.compile(r'(.+?)\s+x\s*('+NUMBER+r')',re.I),True))

def claim(text):
    """Return status and (recipient, item, quantity) for an item-like line."""
    line=re.sub(r'\s+',' ',text).strip(' .,;:|')
    line=re.sub(r'^You (?:haye|heave) (?=obtained |earned |eamed )','You have ',line,flags=re.I)
    m=PREFIX.fullmatch(line)
    if not m:return 'other',None
    who='You' if m[1].lower()=='you have' else m[1].rsplit(' ',1)[0]
    item=m[2]
    if re.fullmatch(r'[0-9,]+ Adena',item,re.I):return 'other',None
    for pattern,reverse in FORMATS:
        q=pattern.fullmatch(item)
        if q:
            name,number=(q[1],q[2]) if reverse else (q[2],q[1])
            # Do not accept a second quantity marker or empty/non-name token.
            if suspicious(name) or not re.search(r'[A-Za-z]',name):return 'invalid',None
            return 'explicit',(who,name,int(number.replace(',','')))
    if suspicious(item):return 'invalid',None
    return 'implicit',(who,item,1)

def suspicious(item):
    # Detect damaged provisional numeric tokens rather than treating them
    # as the item name. Do not reinterpret recipe percentages as stacks.
    return bool(re.search(r'^(?:[0-9]|[+\-][0-9])|\(\s*x?\s*[0-9, +\-]+\s*\)?$|\s+x\s*[0-9, +\-]*$',item,re.I))

def item_name_review_reason(event):
    """Quarantine observed damaged names, never infer a replacement.

    Apply to automatic acquisitions only; the manual review parser remains
    usable for correcting the name, recipient and any ambiguous quantity.
    """
    if not event or event[0]!='item':return None
    name=event[2]
    if not name or not name[0].isalnum():return 'leading_symbol'
    # 0.63.25 reported accepted Iron Cre instead of Iron Ore. No original
    # chat pixels yet: this is a review veto, not an OCR correction rule.
    if name.casefold() in ('iron cre','iron gre','yarnish','hecklace of anguish chain','bloody age insignia'):
        return 'observed_spelling'
    # Actual 0.63.25 party capture: 5 Animal Bone was read as S Animal
    # Bone twice. Do not accept it as a different singular item, or
    # silently infer the amount from the letter.
    if name.casefold()=='s animal bone':return 'observed_quantity_symbol'
    return None


def requires_verification(reads):
    return any(claim(text)[0] in ('explicit','invalid') for text in reads)

def verified_quantity(reads,event,row=None):
    """Require all three strict claims to match the already parsed event."""
    if len(reads)!=3:return False
    claims=[claim(text) for text in reads]
    expected=(event[1],event[2],event[3])
    ok=all(status=='explicit' and value==expected for status,value in claims)
    if active():count('item_quantity_text_consensus' if ok else 'item_quantity_text_conflict')
    if not ok:return False
    if row is not None:
        # A complete verified singular pixel line cannot also contain a
        # stack token. Never let three agreeing OCR passes invent one.
        from item_words import recognise_item_words
        from chat_native import recognise_wisdom_necklace,recognise_wisdom_chain,recognise_blue_diamond_recipe
        if (recognise_item_words(row) is not None or recognise_wisdom_necklace(row)
                or recognise_wisdom_chain(row) or recognise_blue_diamond_recipe(row)):
            if active():count('item_quantity_pixel_conflict')
            return False
    return True
