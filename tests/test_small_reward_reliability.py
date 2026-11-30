"""v0.63.11 native Adena and Soulshot mask replay; no background retained."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import colour_mask,parts,recognise_small_shot
from small_reward import recognise,recognise_small_adena_mask,small_adena_library
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS,row_group

DATA='eJztlsFyozAMht8lZw6SLGz5WTI5UBdmb3vYff/ZXwZSSJMMTdLO7jaZCYPBFtL/WT/s99awhma/10ZCkxtO1OwsEn5C889wquMlJs49URnHxDxOmGfK8dS4UMSsROMUipYyk5SQKRcKZUi56EA995ghhsAaSuIe67ogqmTGosU4d9Eoi0QMSFnYqOU8TmGyFquFCiaQinUU1TKLZ2oWcEt97KkI+4qcRQes68R8TSqGoGFApkPm0Ks/cQqqGr1wBMW5ZapB/Zk1KPtDFGkUBA1shWqm2TOljKCEW4xUA6lmpJBswMpQIipG+SH3ajZgkFBej8pQfmbulXaHZs1DrvDwtWQ38eAFD3txHi/veMQ1DxyyzDzsr+ThQZkRBpkixcrDKg9s24mHp5Do1XnoxAP0zvLozvCgazzsQzzCzEM/wEOWPFB35aFLHixrHnrkIQsentEohnwSDznHQ2ce5jzkhIcSeNiRR/fGQ8PM4wAizA2HFtbVbrWugYetaJDjqXWF89ZFmTZaF5W0aJVwrVV4c6s4uRlNf4d1oakXrRKpsG2yLj+eWNcX8bjQKm88zlmXLKxr4sEbrOs2Hje9SnjioWsexpesy1bWNaDoE+tqt1pX+hiPbda1hYe+8dBN1uUP32Zdd/G4aF16wbr4nXVNPDStrKvZ/frx8/duNC91OHCynVXlsWB6kzgJzxM9N6LgkUE9aKWI06LzJSwR5lK5FGTWtxZCLTp6QAUQNkUNLhqoZakkMMpVJqlHMzXXwyCVOA5Wl0oxGQ3u9SJgn/xdCqk1QRRQpKymjNvqWntMT6ljlxP/1rPLvt1yBeyl6bR58PApjeAp4LYrj82e6psg0KvA+KmEStqghmLrW5Jpc1/VT2W+9AD9aKkfjfrRqB+t9aMr+tGsn29VbMSb9KNZPxr1ozP6wcVn/XihH4/6xS/Vj6p+3aP0K5+kH23Rz476HaqCV5o5vG/mR23Gf6qZ0/do5nv1u2EzPpv5kc0cn838bOZnM/8fzZy/ZTPz8zP7cZ/Z9zSzPZv5Yc18+AOwkD77'
SHOTS={1:['Use Soulshot: No Grade,','Use Soulshot: Ne Grade,','Lise Soulshot: No Grade,'],
       5:['Use Soulshot: Wis Grade,','Use Soulshot: We Grade,','Use Soulshot: Ao Grade,'],
       6:['Use Soulshot: Wis Grade,','Use Soulshot: We Grade,','Use Soulshot: Ao Grade,']}

def rows():
    for i,value,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((18,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(230,250,255) if value=='shot' else (180,195,215)):
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][mask]=(0,170,level) if value=='shot' else (level,level,0)
        yield i,value,row

class SmallRewardReliabilityTests(unittest.TestCase):
    def test_adena_native_glyphs_both_pitches(self):
        for i,value,row in rows():
            if value=='shot':continue
            for pitch in (16,18):
                with self.subTest(row=i,pitch=pitch):
                    sample=row[:pitch]
                    self.assertEqual(row_group(sample,CUSTOM_COLOURS),('adena',))
                    self.assertEqual(recognise(sample,'adena'),(value,))
                    with patch('tracker.single_ocr',side_effect=AssertionError('verified Adena should bypass OCR')):
                        self.assertEqual(list(configured_ocr_rows([sample],CUSTOM_COLOURS,use_templates=True)),[('template_line',f'You have earned {value} Adena.')])
    def test_adena_reordered_digits_and_ambiguous_labels(self):
        _,_,row=next(rows())
        for t in (180,195):
            mask=colour_mask(row,'adena',t)
            a,b=parts(mask,5)[3];digits=parts(mask[:,a:b],1)
            chunks=[mask[:,a+l:a+r].copy() for l,r in digits]
            gaps=[digits[j+1][0]-digits[j][1] for j in range(2)]
            changed=mask.copy();changed[:,a:b]=False;x=a
            for j,k in enumerate((0,2,1)):
                chunk=chunks[k];changed[:,x:x+chunk.shape[1]]=chunk
                x+=chunk.shape[1]+(gaps[j] if j<2 else 0)
            self.assertEqual(recognise_small_adena_mask(changed,t),(134,))
            self.assertIsNone(recognise_small_adena_mask(mask[:,26:],t))
            data={k:set(v) for k,v in small_adena_library(t).items()}
            data.setdefault('d:8',set()).update(data['d:4'])
            with patch('small_reward.small_adena_library',return_value=data):
                self.assertIsNone(recognise_small_adena_mask(mask,t))
    def test_adena_threshold_disagreement_rejected(self):
        _,_,row=next(rows())
        with patch('small_reward.recognise_mask',return_value=None),patch('small_reward.recognise_small_adena_mask',side_effect=[(143,),(145,)]):
            self.assertIsNone(recognise(row,'adena'))
    def test_three_soulshot_failures_at_both_pitches(self):
        for i,value,row in rows():
            if i not in SHOTS:continue
            for pitch in (16,18):
                with self.subTest(row=i,pitch=pitch):
                    sample=row[:pitch]
                    self.assertTrue(recognise_small_shot(sample))
                    self.assertFalse(recognise_small_shot(sample[:,26:]))
                    with patch('tracker.single_ocr',side_effect=SHOTS[i]):
                        self.assertEqual(list(configured_ocr_rows([sample],CUSTOM_COLOURS,use_templates=True)),[('template_line','Use Soulshot: No Grade.')])
