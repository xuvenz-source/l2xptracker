"""Independent text quantity verification for configured loot OCR.

The current C1 captures validate singular rewards, not stack syntax.
Explicit quantity formats are provisional. Require three independently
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

def requires_verification(reads):
    return any(claim(text)[0] in ('explicit','invalid') for text in reads)

def verified_quantity(reads,event):
    """Require all three strict claims to match the already parsed event."""
    if len(reads)!=3:return False
    claims=[claim(text) for text in reads]
    expected=(event[1],event[2],event[3])
    ok=all(status=='explicit' and value==expected for status,value in claims)
    if active():count('item_quantity_text_consensus' if ok else 'item_quantity_text_conflict')
    return ok
