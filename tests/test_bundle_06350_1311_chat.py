"""Final 0.63.50 13:11 UTC training evidence, complete visually verified rows."""
import base64,zlib,hashlib,unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from chat_native import colour_mask
from verified_rewards_06330 import recognise
from tracker import configured_ocr_rows,parse

META=[
('adena',16,'You have obtained 148 Adena.'),
('item',16,'You have obtained Charcoal.'),
('xp',17,'You have acquired 761 XP and 37 SP.'),
('item',17,'You have obtained Blue Diamond Necklace Gem.'),
('item',17,'You have obtained Blue Diamond Necklace Gem.'),
('shot',17,'Use Antidote.'),
('adena',17,'You have obtained 168 Adena.'),
('adena',19,'You have obtained 128 Adena.'),
('item',19,'You have obtained Charcoal.'),
('adena',19,'You have obtained 178 Adena.'),
]
DATA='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'
COLOURS={'adena':((194,194,0),(255,255,0)),
         'item':((0,249,0),(0,255,0)),
         'xp':((244,0,244),(255,0,255)),
         'shot':((0,170,249),(0,170,255))}

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if hashlib.sha256(raw).hexdigest()!='8465a88ea66ab4c02d55d53ec242e969d9be53e3799dd9d877c2485c8300ab89':
        raise ValueError('1311 chat mask integrity')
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

class Bundle1311ChatTests(unittest.TestCase):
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
