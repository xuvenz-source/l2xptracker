"""76.15% screenshot replay: numeric crop only, quantized to reader mask classes."""
import base64,zlib,unittest
from decimal import Decimal
from unittest.mock import patch
import numpy as np
from PIL import Image,ImageOps
from status_digits import recognise_status,recognise_mask,filled_xp_reads
from leveling import read_number

DATA='eJytU0EOwzAM4oDl7P8fXrDTNXE7pYdySYIRhkolX0RbMJHrDCdLIoY6Cz4L6AI7SzrngcWTEhi7zoogUJI5JVICX1MHm/M+8H6xWqtCSgsz51+z3k5mfq159VMkqM4iPsySD6+9GTjEXFcPs5EcfBQNIZHw3gyIG7LoviWktUwG4FiC9lsS+R0PzJBlfbhmPJgbTh6mz2DbmhkFgdOs5bNhPlHN3vyb+AW2iBXT'

def crop():
    # Preserve the original 140/175 luminance, neutrality and lavender
    # classifications; discard other screenshot colour/context information.
    flags=np.frombuffer(zlib.decompress(base64.b64decode(DATA)),np.uint8).reshape(12,77)
    rgb=np.zeros((*flags.shape,3),np.uint8)
    for flag,colour in {0:(40,30,10),4:(35,35,35),5:(150,150,150),7:(200,200,200),8:(110,110,140),9:(151,151,165)}.items():
        rgb[flags==flag]=colour
    return Image.fromarray(rgb)

class FilledXPTests(unittest.TestCase):
    def test_verified_screenshot_mask_classes(self):
        im=crop();gray=np.asarray(im.convert('L'))
        self.assertIsNone(recognise_mask(gray>=140,'percent',140))
        self.assertEqual(filled_xp_reads(im,gray),['76.15%','76.15%'])
        with patch('leveling.read_number_ocr',side_effect=AssertionError('native recognition should suffice')):
            self.assertEqual(read_number(im,'percent'),Decimal('76.15'))

    def test_padding_and_clipping(self):
        im=crop()
        self.assertEqual(recognise_status(ImageOps.expand(im,border=(1,1,2,1)),'percent'),Decimal('76.15'))
        self.assertIsNone(recognise_status(im.crop((17,0,77,12)),'percent'))
        self.assertIsNone(recognise_status(im.crop((0,0,58,12)),'percent'))
        a=np.array(im);a[5,18:20]=0
        self.assertIsNone(recognise_status(Image.fromarray(a),'percent'))

    def test_partial_grayscale_conflict_rejected(self):
        with patch('status_digits.recognise_mask',side_effect=['76.75%',None,'76.15%','76.15%']):
            self.assertIsNone(recognise_status(crop(),'percent'))

    def test_no_coloured_fill_does_not_enable_new_path(self):
        im=crop().convert('L')
        self.assertIsNone(filled_xp_reads(im,np.asarray(im)))
