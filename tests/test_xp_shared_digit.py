"""Native XP evidence (94.43%), reduced to exact recognition mask classes."""
import base64,zlib,unittest
from decimal import Decimal
from unittest.mock import patch
import numpy as np
from PIL import Image,ImageOps
from status_digits import recognise_status,filled_xp_reads,recognise_mask
from leveling import read_number
from font_library import EXTRA,TEMPLATES,string_mask

DATA='eJytU9kShCAMy0OYuP//w9sDRDlGH8wMSGgJbS3A5yBoQAxnucnTFoRLzNvHiL47WpNXu0+mNx3/DSAlkbniYGG3U2V0CEzhmbMND0C6xld5s8umskhvryfe9ZJHxaqeFvnu9Djodc4ir53TF3rw+pTwv91/cv/bJgy+DBB5ToHu3rh10JGJa6zITjDK7D0nRDyo1wQ3GWR8poYXeiiqCiXza0klR/ZL3Go985xvCygWV73Gcf1OemR7Wv39MeftA8P5QBcOH+MPpUMWAA=='

def crop():
    flags=np.frombuffer(zlib.decompress(base64.b64decode(DATA)),np.uint8).reshape(14,80)
    rgb=np.zeros((*flags.shape,3),np.uint8)
    for flag,colour in {0:(40,30,10),4:(35,35,35),5:(150,150,150),7:(200,200,200),8:(110,110,140),9:(151,151,165)}.items():
        rgb[flags==flag]=colour
    return Image.fromarray(rgb)

class XPSharedDigitTests(unittest.TestCase):
    def test_native_94_43_mask_replay_without_tesseract(self):
        im=crop()
        self.assertEqual(filled_xp_reads(im,np.asarray(im.convert('L'))),['94.43%','94.43%'])
        with patch('leveling.read_number_ocr',side_effect=AssertionError('native recognition must suffice')):
            self.assertEqual(read_number(im,'percent'),Decimal('94.43'))

    def test_digit_three_is_reusable_in_other_positions(self):
        for threshold in (140,175):
            glyphs=dict(TEMPLATES['percent'][threshold],**{'3':EXTRA[threshold]['3']})
            mask=np.zeros((14,80),bool)
            x=5
            for c in '33.33%':
                part=string_mask(glyphs[c])
                y=10 if c=='.' else 3
                mask[y:y+part.shape[0],x:x+part.shape[1]]=part
                x+=part.shape[1]+2
            self.assertEqual(recognise_mask(mask,'percent',threshold),'33.33%')

    def test_preserve_clipping_and_conflict_rejection(self):
        im=crop()
        self.assertEqual(recognise_status(ImageOps.expand(im,border=2),'percent'),Decimal('94.43'))
        self.assertIsNone(recognise_status(im.crop((18,0,80,14)),'percent'))
        self.assertIsNone(recognise_status(im.crop((0,0,61,14)),'percent'))
        with patch('status_digits.recognise_mask',side_effect=[None,None,'94.43%','94.48%']):
            self.assertIsNone(recognise_status(im,'percent'))
