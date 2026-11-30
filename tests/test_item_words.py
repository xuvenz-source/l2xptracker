"""Visually verified v0.63.15 item drops; only threshold masks retained."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from item_words import recognise_item_words,recover_item_words,word_library
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS
from test_item_drop_evidence_06314 import rows as historical_rows,RECIPE

DATA='eNrtlkFygzAMRe/SNYsvWdjyWTJZEELuf4RKdgi0QEqbTqfthEUAW/62pZdvDofUHA5tw6HJDUc0Lwq/GOOl9ii1KXK56bWH1F7kFpsIJVJkKYBVAXtjnmKVxhGBCNyHDO1tllPKvZwQaYAwaWDRAX0AYlIWlkSDBQUQKJJHsiKTS9fFia3Axpg8o/VG1jKVgqyjtS4PVW/0eUuktlUg+w9r582Zyou4ntpQj7MO8glsHWsC9hyGIkAucHGBLvUaoJlxKQKesTQToLmAJdN3YAKulcuaolhOfTW+AxMgT3k3CXAVqDkQiZ5SX6I3VwEviriAV5Etxb0LlBzYzoqADQ44W3iwJA4WMlDuLCBR51XoA7OerQrqRSVVq0JnNxNItoXO1/pybPaSJT9EFm5kYU4W1siyQiYsyaIZWViQhStZuJLlUVtkYSILlSyMZJW64j5Z2EEWPkcW7ySLZmThHVlwssYqjGRhi6x+IitWsnQkC7Wo62Qdja38dK6yj7/jXPwNzjXx9XSup3P9bueKG85FeMC65FHA+OvWlfZYV/a/wM26ePujS75uXe1dwPKj1hUf/ujy9PpG3gpIFdhhXbLLui5/y7o+PhSxThbdPRSxPBT/oXV936F4x7oKWdCtj67jK5xB+Po='
CHAIN='Necklace of Wisdom Chain'
READS={
7:['You haye obtained Necklace of Yisdom Chain.','You heave obtained Necklace of Wisdom Chain,','You have obtained Necklace of Wisdom Chain.'],
9:['You haye obtained Necklace of Yisdom Chain.','You heave obtained Necklace of Wisdom Chain,','You have obtained Hecklace of Wisdom Chain.'],
10:['You have obtained Necklace of Wisdom Chain.','You heave obtained Necklace of Wisdom Chain.','You haye obtained Necklace of Yisdom Chain.'],
}

def rows():
    for index,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((19,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(230,250)):
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][m]=(0,level,0)
        yield index,row

class ItemWordTests(unittest.TestCase):
    def test_three_new_drops_and_pipeline(self):
        for i,row in rows():
            with self.subTest(i=i):
                self.assertEqual(recognise_item_words(row),CHAIN)
                with patch('tracker.single_ocr',side_effect=READS[i]):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(result,[('template_line','You have obtained '+CHAIN+'.')])
                self.assertEqual(parse(result[0][1]),('item','You',CHAIN,1,0))

    def test_historical_recipe_and_chain(self):
        for i,row in historical_rows():
            name='Recipe: Blue Diamond Necklace' if i==6 else CHAIN
            with self.subTest(i=i):
                self.assertEqual(recognise_item_words(row),name)
                self.assertEqual(recover_item_words(row,RECIPE if i==6 else READS[7]),'You have obtained '+name+'.')

    def test_padding_and_changed_interword_spacing(self):
        _,row=next(rows())
        for height in (14,19,25,40):
            # The nine-pixel chain text fits with clear edges at any height.
            ys=np.flatnonzero((row[:,:,1]>=230).any(1))
            sample=np.zeros((height,349,3),np.uint8)
            sample[2:2+len(ys)]=row[ys[0]:ys[-1]+1]
            self.assertEqual(recognise_item_words(sample),CHAIN)
        # Alter a word gap without altering any glyphs.
        shifted=row.copy();shifted[:,250:]=0
        shifted[:,251:284]=row[:,250:283]
        self.assertEqual(recognise_item_words(shifted),CHAIN)

    def test_quantity_recipient_and_unknown_item_never_guessed(self):
        _,row=next(rows())
        for conflicting in ('You have obtained 2 Necklace of Wisdom Chain.',
                            'You have obtained Necklace of Wisdom Chain (2).',
                            'You have obtained Necklace of Wisdom.',
                            'Another has obtained Necklace of Wisdom Chain.',
                            'You have obtained Recipe: Blue Diamond Necklace.'):
            self.assertIsNone(recover_item_words(row,READS[7][:2]+[conflicting]))
        self.assertIsNone(recognise_item_words(row[:,26:]))
        self.assertIsNone(recognise_item_words(row[:,:265]))
        self.assertIsNone(recognise_item_words(row[:,:,[1,0,2]]))
        damaged=row.copy();damaged[:,250:283]=0
        self.assertIsNone(recognise_item_words(damaged))

    def test_duplicate_word_label_is_ambiguous(self):
        _,row=next(rows())
        lib={k:labels|{'Unknown'} for k,labels in word_library().items()}
        with patch('item_words.word_library',return_value=lib):
            self.assertIsNone(recognise_item_words(row))
