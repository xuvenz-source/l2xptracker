"""Initial v0.63.12 native reward mask replays, no background retained."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import colour_mask,parts,recognise_small_shot
from small_reward import recognise,recognise_small_xp_mask,small_xp_library
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS

DATA='eJztWctu4zAM/JecfRhKtEV/S5BDoKjY2y6we9jP36HkNElbLJrEbR6wgbi2wqGp4ZBw2PVautXfX6tuve67EDsJXYB1K4MfASeH1aVoEYV/U1tUXiqkJKh+gJmWFCYIQfeYAbniYFH4RY4jLLtrKaqjDlJoZSoQpdtCg2bPjwbD6M4cXl0jEAOpNxWTiZEw2VeMwPqGGT1AteAYcSOYqZ/pR3y1xZXpYcIEtcgN7zEvjkHyR2RyMB4wkl4xdYnPnTAIe1rEcUfPEX9O24/q4KFpvRwxYQyVt2MMlJxF7PhF5G1B1CjbSEySLVIe5KWSjF01SLQgJfJhYs4+vgaz2nRnChCnAsSlAsSrAHGGAGUmAeJzAsR7AXrm3woQtxFgPghweFwBbijB0K1+//j5Z2qH2o2dxJ5irLKhAtyTb4P3g/sUXyJDUqXZTpV4v8y6XyIkiOToF5SGld5izBSkDe5QixShBnQvIUrETALvxklAfqZMmE2IMcOBGQhMHYiicVFHMSlWEkPqsQ2amC8qFWOVJE+jxOI+PaQtZWD+6T06Nt+A2g3Vt9aKhA5p28KIHoKEqgCJNaFehbsQKZwcGV0QI0EadbAUpmp+w5+c8Kdz8odj/tD4Q+MPp/zhP/x5GNn5E+dvuJI/NP7Q+MMxf0NrNc6fHPHHPTh/wxn82dX8ofK3vRv+MAt/XsxxKeZHK2Z8VTFfy9+3FPNc/D1jMeuhmPXxihnfU8zpU8X8nr+HKOZyL8X8vfw9YzH3+5mD3vgn3+Uzh3AnP/mWmcPFmKmW72fmgLcClHNmDvZoMwdZZg7eDIfLBrDXalFmbIZfPv96N4AVpKUZzol5sgHsjZrh5QJcmmFthmmW/0bd9M3wzGYYrm+Gy5vhzJj7b4aP8Ga4NMOLMd4MN/8Apk93PA=='
SHOTS={2:['Use Soulshot: Mio Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Heo Grade,'],
       3:['Use Soulshot: Hi Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Heo Grade,'],
       4:['Use Soulshot: Hi Grade,','Use Soulshot: No Grade,','Lise Soulshot: Heo Grade,']}

def rows():
    for i,kind,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((18,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(235,245) if kind=='xp' else (230,250,255)):
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][mask]=(level,0,level) if kind=='xp' else (0,170,level)
        yield i,kind,row

class SmallWordGlyph06312Tests(unittest.TestCase):
    def test_latest_four_xp_failures_at_both_pitches(self):
        for i,kind,row in rows():
            if kind!='xp':continue
            ys=np.flatnonzero(colour_mask(row,'xp',235).any(1))
            for pitch in (16,18):
                sample=np.zeros((pitch,349,3),np.uint8)
                sample[2:2+len(range(ys[0],ys[-1]+1))]=row[ys[0]:ys[-1]+1]
                with self.subTest(i=i,pitch=pitch):
                    self.assertEqual(recognise(sample,'xp'),(292,11))
                    with patch('tracker.single_ocr',side_effect=AssertionError('verified XP should bypass OCR')):
                        self.assertEqual(list(configured_ocr_rows([sample],CUSTOM_COLOURS,use_templates=True)),[('template_line','You have acquired 292 XP and 11 SP.')])
    def test_latest_three_shot_failures(self):
        for i,kind,row in rows():
            if kind!='shot':continue
            with self.subTest(i=i):
                self.assertTrue(recognise_small_shot(row))
                self.assertFalse(recognise_small_shot(row[:,26:]))
                with patch('tracker.single_ocr',side_effect=SHOTS[i]):
                    self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line','Use Soulshot: No Grade.')])
    def test_new_word_and_digit_variants_do_not_permit_unknown_or_ambiguous_text(self):
        for i,kind,row in rows():
            if kind!='xp':continue
            for t in (235,245):
                with self.subTest(i=i,t=t):
                    mask=colour_mask(row,'xp',t)
                    self.assertEqual(recognise_small_xp_mask(mask,t),(292,11))
                    a,b=parts(mask,5)[2]
                    damaged=mask.copy();damaged[:,a:b]=False
                    self.assertIsNone(recognise_small_xp_mask(damaged,t))
                    data={k:set(v) for k,v in small_xp_library(t).items()}
                    data.setdefault('d:7',set()).update(data['d:1'])
                    with patch('small_reward.small_xp_library',return_value=data):
                        self.assertIsNone(recognise_small_xp_mask(mask,t))
