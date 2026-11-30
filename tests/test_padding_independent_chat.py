"""Native 19-pixel XP evidence and padding-invariance checks."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import colour_mask,recognise_small_shot,recognise_shot_words
from small_reward import recognise,recognise_small_xp_mask
from test_small_xp_spacing import rows as prior_xp
from test_small_reward_reliability import rows as prior_rewards
from test_shot_word_pairs import composed
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS

DATA='eNrtl9FuwjAMRf+lz510nZjG+ZaKBxTK66S97PdnJ92ADVVjjLExRyoqbq7thqtDMo7d0+PzA0LXj+OqD7Gn0AdI3wlsBBwNqaEoEZPepRZkDTEwJTCf0MwhhhBC4FfNgNJ0iKQPSsyQYqlpYs48kFZgYQKxpp10QpuvFwdBtmQmr6kRVAOqX6qmqIbCPL9qCLJqmmwNsgTT1AhE2D41D1m09VU0w6zRruOkNWbNzjSINr3oGuS9htKbpoa07mGdOshaO6hDVqe9D/NgrXG9zZg1grpuhxqwrlnEVh9YG5M2E2kTVZNog1QG2tVFxrZOSDpDl4RO/jBnj+tounV/cwOitNTVgHhvQDoyIC0aUM30MwbkYwPiywakSwxY9gYc/q4B12rBhsPoOHQcOg4dh45DwyE7DhfdKB/dmKyE4/D+cPg5Ay7jkOQ2/8eOw2/B4eA49N2h43DRgL9yd+g4vAYOxXHoOHQc+mHZcWg4zI7Dcw/LjsP73h1ehEM/LP9lHBLOx2Hw3aHj0HF4L4fl7Djc45Ach45Dx6HvDv83DtcvUGooww=='

def native_rows():
    for name,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((19,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(235,245)):
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][mask]=(level,0,level)
        yield name,row

def padded(row,kind,height):
    t=235 if kind=='xp' else 180
    ys=np.flatnonzero(colour_mask(row,kind,t).any(1))
    glyphs=row[ys[0]:ys[-1]+1]
    result=np.zeros((height,row.shape[1],3),np.uint8)
    result[1:1+len(glyphs)]=glyphs
    return result

class PaddingIndependentTests(unittest.TestCase):
    def test_verified_xp_at_every_complete_supported_height(self):
        _,row=next(prior_xp())
        for height in range(14,41):
            with self.subTest(height=height):
                sample=padded(row,'xp',height)
                self.assertEqual(recognise(sample,'xp'),(292,11))
                self.assertIsNone(recognise(sample[1:],'xp'))
        self.assertIsNone(recognise(padded(row,'xp',41),'xp'))

    def test_native_19_pixel_evidence(self):
        for name,row in native_rows():
            with self.subTest(name=name):
                self.assertEqual(recognise(row,'xp'),(292,11))
                with patch('tracker.single_ocr',side_effect=AssertionError('verified row should bypass OCR')):
                    self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line','You have acquired 292 XP and 11 SP.')])

    def test_adena_and_shot_padding(self):
        for _,value,row in prior_rewards():
            if value=='shot':continue
            for height in (11,17,19,27,40):
                self.assertEqual(recognise(padded(row,'adena',height),'adena'),(value,))
        for height in (17,19,27,40):
            row=composed(height)
            self.assertTrue(recognise_shot_words(row))
            self.assertTrue(recognise_small_shot(row))
            self.assertFalse(recognise_small_shot(row[:,26:]))

    def test_complete_height_does_not_permit_edge_or_digit_conflict(self):
        _,row=next(native_rows())
        mask=colour_mask(row,'xp',235)
        mask[-1,23]=True
        self.assertIsNone(recognise_small_xp_mask(mask,235))
        with patch('small_reward.recognise_xp16',return_value=None),patch('small_reward.recognise_mask',return_value=None),patch('small_reward.recognise_small_xp_mask',side_effect=[(292,11),(202,11)]):
            self.assertIsNone(recognise(row,'xp'))
