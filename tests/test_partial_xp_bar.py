"""Native 36.63% XP crop, quantized to the exact reader mask classes."""
import base64,zlib,unittest
from decimal import Decimal
from unittest.mock import patch
import numpy as np
from PIL import Image,ImageOps
from status_digits import recognise_status,recognise_mask,filled_xp_reads
from leveling import read_number

DATA='eJytVFsOxCAI5AOCe/8LL+VhkdKtyXaMQQRGMCIiAsoUHCsVDphQzbdsndxi38bbGBV/8n0KEJnZbVx8TXc7Nw5Nfsnvhs4my6Amv8oHM7KniyXreOaTDGmp6yQJnfy4ju7Kd7yEqDlHZD0q37g/eUNjj6+v+MLH8ig1lgoflbw3+eY9TRmE6z75GQ98w1oq+gk0WYCkLzI15dmarwPimCnRv4ew/Q5Pf8gXtQcTkg=='

def crop():
    flags=np.frombuffer(zlib.decompress(base64.b64decode(DATA)),np.uint8).reshape(14,80)
    rgb=np.zeros((*flags.shape,3),np.uint8)
    for flag,colour in {0:(40,30,10),4:(35,35,35),5:(150,150,150),7:(200,200,200),8:(110,110,140),9:(151,151,165)}.items():
        rgb[flags==flag]=colour
    return Image.fromarray(rgb)

class PartialXPBarTests(unittest.TestCase):
    def test_native_crop_bypasses_old_coverage_gate(self):
        im=crop();gray=np.asarray(im.convert('L'))
        r,g,b=np.asarray(im,dtype=np.int16).transpose(2,0,1)
        lavender=(r>=80)&(b-r>=10)&(b-g>=10)
        self.assertLess(np.count_nonzero(lavender.sum(1)>=gray.shape[1]*.35),3)
        self.assertIsNone(recognise_mask(gray>=140,'percent',140))
        self.assertEqual(recognise_mask(gray>=175,'percent',175),'36.63%')
        self.assertEqual(filled_xp_reads(im,gray),['36.63%','36.63%'])
        with patch('leveling.read_number_ocr',side_effect=AssertionError('native masks should suffice')):
            self.assertEqual(read_number(im,'percent'),Decimal('36.63'))

    def test_partial_fill_at_different_widths(self):
        # Keep exact white glyphs and use a synthetic left-hand fill.
        source=np.asarray(crop(),dtype=np.int16)
        g=np.asarray(crop().convert('L'))
        neutral=(source.max(2)-source.min(2)<=8)
        for width in (4,8,16,24,40,64):
            rgb=np.zeros((14,80,3),np.uint8)
            rgb[2:12,:width]=(110,110,140)
            rgb[3,:width]=(151,151,165)
            rgb[neutral&(g>=140)]=150
            rgb[neutral&(g>=175)]=200
            im=Image.fromarray(rgb)
            with self.subTest(width=width):
                self.assertEqual(recognise_status(im,'percent'),Decimal('36.63'))

    def test_scattered_colour_is_not_a_fill(self):
        rgb=np.asarray(crop().convert('L').convert('RGB')).copy()
        rgb[3,:16]=35
        for y,x in ((2,1),(3,3),(4,5),(6,7),(8,9)):
            rgb[y,x]=(151,151,165)
        im=Image.fromarray(rgb)
        self.assertIsNone(filled_xp_reads(im,np.asarray(im.convert('L'))))

    def test_clipping_and_conflicts_still_rejected(self):
        im=crop()
        self.assertEqual(recognise_status(ImageOps.expand(im,border=2),'percent'),Decimal('36.63'))
        self.assertIsNone(recognise_status(im.crop((18,0,80,14)),'percent'))
        self.assertIsNone(recognise_status(im.crop((0,0,62,14)),'percent'))
        with patch('status_digits.recognise_mask',side_effect=[None,'36.83%','36.63%','36.63%']):
            self.assertIsNone(recognise_status(im,'percent'))
        with patch('status_digits.recognise_mask',side_effect=[None,None,'36.63%','36.83%']):
            self.assertIsNone(recognise_status(im,'percent'))
