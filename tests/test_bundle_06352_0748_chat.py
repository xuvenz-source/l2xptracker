"""First 0.63.52 07:48 UTC training evidence, complete visually verified rows."""
import base64,zlib,hashlib,unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from chat_native import colour_mask
from verified_rewards_06330 import recognise
from tracker import configured_ocr_rows,parse

META=[
("xp",14,"You have acquired 692 XP and 33 SP."),
("shot",16,"Use Soulshot: D Grade."),
("shot",16,"Use Soulshot: D Grade."),
("shot",16,"Use Soulshot: D Grade."),
("xp",16,"You have acquired 692 XP and 33 SP."),
("shot",17,"Use Soulshot: D Grade."),
("shot",17,"Use Soulshot: D Grade."),
("shot",17,"Use Soulshot: D Grade."),
("shot",17,"Use Soulshot: D Grade."),
("item",18,"You have obtained Blue Diamond Necklace Gem."),
("item",18,"You have obtained Blue Diamond Necklace Gem."),
("item",18,"You have obtained Thread."),
]
DATA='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'
COLOURS={'adena':((194,194,0),(255,255,0)),
         'item':((0,249,0),(0,255,0)),
         'xp':((244,0,244),(255,0,255)),
         'shot':((0,170,249),(0,170,255))}

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if hashlib.sha256(raw).hexdigest()!='7ffe745c8c9b42833c5e8cf8156373b98612cdfb210d39b940654a990233cdf9':
        raise ValueError('0748 chat mask integrity')
    offset=0
    for kind,h,line in META:
        size=(h*345+7)//8
        lo,hi=(np.unpackbits(np.frombuffer(raw[offset+i*size:offset+(i+1)*size],np.uint8),count=h*345).reshape(h,345).astype(bool) for i in (0,1))
        offset+=2*size
        if np.any(hi&~lo):raise ValueError('Threshold nesting')
        row=np.zeros((h,345,3),np.uint8)
        row[lo]=COLOURS[kind][0];row[hi]=COLOURS[kind][1]
        yield kind,line,row,lo,hi
    if offset!=len(raw):raise ValueError('Trailing foreground bytes')

class Bundle0748ChatTests(unittest.TestCase):
    def test_disputed_foregrounds_recover_verified_events_without_ocr(self):
        for kind,line,row,lo,hi in cases():
            with self.subTest(line=line):
                self.assertEqual(recognise(row,kind),line)
                with patch('tracker.tahoma_active',return_value=True),patch(
                        'tracker.single_ocr',side_effect=AssertionError('Unexpected OCR')) as ocr:
                    out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(out),1)
                self.assertEqual(out[0][0],'template_line')
                self.assertEqual(parse(out[0][1]),parse(line))
                ocr.assert_not_called()

    def test_altered_threshold_and_extra_ink_never_use_exact_witness(self):
        for kind,line,row,lo,hi in cases():
            y,x=np.argwhere(hi)[0]
            changed=row.copy();changed[y,x]=COLOURS[kind][0]
            self.assertIsNone(recognise(changed,kind))
            extra=row.copy();extra[0,20]=COLOURS[kind][1]
            self.assertIsNone(recognise(extra,kind))

    def test_short_xp_exception_is_exact_not_general_boundary_permission(self):
        rows=list(cases())
        kind,line,short,_,_=rows[0]
        self.assertEqual(short.shape[0],14)
        self.assertEqual(recognise(short,kind),line)
        kind,line,other,_,_=rows[4]
        self.assertEqual(recognise(other,kind),line)
        # The other complete 16px witness is not authorized when cropped
        # to a 14px boundary, even with its original exact foreground.
        self.assertIsNone(recognise(other[2:],kind))
