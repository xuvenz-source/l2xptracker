"""Verified No Grade Soulshot word-pair replays, final v0.63.15 archive."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import recognise_shot_words,recognise_small_shot
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS

DATA='eNrtlk1uwyAQhe+StRdvfsDDWawsIsr9r9A3QVbTRVqpqZq2siUjYJjh8ekJe9tk2bayqC9tESvLKRx8pLNRCFuOq+5TCM7F7FxjOrvd9ymmqEi37HT3GCXMejCrZkEfMiRcnXHmejRFhChHjRNZMNsID+XyiCLqwjg3YBYXD88sYcGxUlLBRX1Vhrh983Bh2JvYyJop6SKUkW9JdQ2hYDoz8mjX02ZBrp0yLCUwrE6NhhUDFoYXtSboRnUqAetuXmPV03n5lJ9f+cXD/JD8eJ43fpj8MPnhPT98wC9l9OQnya9+jR92fpj8MPnhll9F3/nJDT+eIflV8juToP1eF+L5Lly/0YX9cOFdF5bDhT90Fx4uvO/CenyR/9hdOP6hC+X4MTwuw2fYsN/Y8PwKBFClog=='
READS={
1:['Use Soulshot: Wie Grade,','Use Soulshet: Wo Grade,','Lise Soulshot: Heo Grade,'],
3:['Use Soulshot: Hi Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Ao Grade,'],
5:['Use Soulshot: Hi Grade,','Use Soulshot: No Grade,','Lise Soulshot: Heo Grade,'],
6:['Use Soulshot: Hi Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Heo Grade,'],
11:['Use Soulshot: Ni Grade,','Use Seulshot: Wo Grade,','Lise Soulshot: Ao Grade,']
}

def rows():
    for i,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((19,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(230,255)):
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][m]=(0,170,level)
        yield i,row

class ShotWord06315Tests(unittest.TestCase):
    def test_latest_five_native_word_pairs(self):
        for i,row in rows():
            with self.subTest(i=i):
                self.assertTrue(recognise_shot_words(row))
                self.assertTrue(recognise_small_shot(row))
                self.assertFalse(recognise_small_shot(row[:,26:]))
                with patch('tracker.single_ocr',side_effect=READS[i]):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(result,[('template_line','Use Soulshot: No Grade.')])

    def test_quantity_grade_and_alias_safeguards(self):
        _,row=next(rows())
        damaged=row.copy();damaged[:,105:119]=0
        self.assertFalse(recognise_small_shot(damaged))
        with patch('tracker.single_ocr',side_effect=READS[1]),patch('tracker.recognise_small_shot',return_value=False):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))[0][0],'uncertain:consumable')
        with patch('tracker.single_ocr',side_effect=['Use Soulshot: D Grade.',*READS[1][1:]]):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))[0][0],'uncertain:consumable')
