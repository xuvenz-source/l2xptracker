"""Character status OCR regression; only numeric crops from supplied game sample."""
import base64,zlib,unittest,shutil
from decimal import Decimal
from unittest.mock import patch
from PIL import Image
from leveling import read_number,read_number_ocr,parse_number

CROPS={
'level':((20,17),'eJxdkDtPwlAYhn+BtOAlIZoYE893vmMa4sGUSL/2XCg1pmXVwSBeZjajP4DZsRMDTYnEwQH9hxYaF5/xmd73CSjSZjCwRmtbYXQUXgaIKLZgDUfq86B2WVa7QJg+RyWBAVUwxqTq4hWhkKkCmQAk50BZFzFRQsC4LIsJwO28zBPOwWqBjOTupOhQ/rT/NmUAQ42o0+ji7nMv+zmEh8XJmYgVJ9/rZS/vjlnvXA9XLS0GIQ99z3/+8Np63UjjlbNxiCYdl8qNs2+3d79wxdYxtbDNgCh/jF+nLnAbcs5mX2WxtOxmvsxPDwAscZTpUcNtOceJcJvtDoAhrL5Vo/6+RRIU4aZMlWE0qssQUoj4v1b4C5f0T74='),
'percent':((46,12),'eJw9kT9v00AYh78EPp8V+Xw+nx3c2I7/yE7sRLUVYnAydCgS7FSBHbKxIFUwsTB1ytC1EzPqhMSQAdFQWBASslnCwMQHMO+5gmd49XvufYeTfhY3BFzAdMZNbjCdUqozpus6qAkLUwxxVgoyrqp2Xs7n5Q2JQZwuzBzNv1t6xJoMaQReVdUi1d/8aJ5Z83vVsuqwNg1ZLBdVaT+8psvlk1+v+HCrwyLPi4Ke/1bwtxMLYt7hla1SFMVh//h7q8xmdX7Fz9YKLCaAsg9kK22U6XRyQ4pbkOnB0fa5CLXy7kGNOSxGgNwSL5FbeTz6BwhMdf1Fgdfxqn55uUI8GY8d13WlVrIHMNz/CHGcx3sDAndVabC/vz0mnjcEUHOHaAeN5AsZ+gBqEaSrP7td+7bne/jy5GP61Qz8ENAe7RH6+VQKCep5YRhFNlzfDgKMJAg4Mo5qqUbXgzBMgIicfvp8ihj8/dAAH2mb3UaL4zihr9+/YCNytrq1bi/kOM4Eoa5gWc8y9iGwhQ81LKsphIBizLKY9UyKkZmmomZo2YDCmYG4RKHvrnVNg/6p0TXO+30Odxr5C8m6lbI=')}
def crop(kind):
    size,data=CROPS[kind];return Image.frombytes('L',size,zlib.decompress(base64.b64decode(data)))

class StatusOCRTests(unittest.TestCase):
    def test_punctuation_spacing(self):
        self.assertEqual(parse_number('0. 14 %','percent'),Decimal('0.14'))
        for text in ('014%','0.14','0.1 4%','/','505/505','101.00%'):
            self.assertIsNone(parse_number(text,'percent'))
    def test_fallback_and_conflict(self):
        with patch('pytesseract.image_to_string',side_effect=['','20','20']) as read:
            self.assertEqual(read_number_ocr(crop('level'),'level'),20);self.assertEqual(read.call_count,3)
        with patch('pytesseract.image_to_string',side_effect=['0.14%','0.74%']) as read:
            self.assertIsNone(read_number_ocr(crop('percent'),'percent'));self.assertEqual(read.call_count,2)
        with patch('pytesseract.image_to_string',side_effect=['','0.14%','','0.74%']):
            self.assertIsNone(read_number_ocr(crop('percent'),'percent'))
    def test_no_invented_digits(self):
        with patch('pytesseract.image_to_string',return_value='014%'):
            self.assertIsNone(read_number_ocr(crop('percent'),'percent'))
    @unittest.skipUnless(shutil.which('tesseract'),'Tesseract not on PATH')
    def test_supplied_status_pixels(self):
        self.assertEqual(read_number(crop('level'),'level'),20)
        self.assertEqual(read_number(crop('percent'),'percent'),Decimal('0.14'))


# Numeric-only crop from the reported calibration failure (60.27% XP).
# No character name, chat or other game context retained.
def bright_bar_crop():
    return Image.frombytes('L',(80,14),zlib.decompress(base64.b64decode('eJxlk89P02AYx/8JWSAxA7r2bbu2b9+2a7duHfsB24AKghj5ERMkYcBiOEwLQuEiws7KQcLVoyf14EWumnAwaNCEwMFsxAQTTLx5IvPp2NDUT5qnT7/v87598z7vl0cAQ9M0gxDLhz1EUZRkggUOdJblOBYCi5hLaI8QFQrRzZxBHB/moaBRgSr/sTFmTMBrMUPkgdUr9fHtiKyOblRGCcZYn9jEQWSRLi2Xy+U9CoVGKBR2/Ty/aX8ku7uOtf2ttjzwtCVPjb2vHeUndvVT4H3PxvyPCi3vd/cDA4OD8Ni2fQPw7+7JmPk7L1a2rBc/ee54wW7p6tECN1rDFVIjOH6uLFZTn+gdpyP9D5lMNptd9zFr7q/QmRVHPLMYO1sLt/Q+hzZInV8nMWRuv+Kdase7O9UOxrKSLaxGvuQjuVY/PuwZKrN1aRoCu+RcUspp/I/NLuf+9JR43sOW56pbe8UAY5hNYg1Mc8YHc7LWOf5GHaHq1OQ9CFcDqXDVCWqQGMtvO0fuBgPC2dj+rSBuInlgLJd80HWaMCcli63ZVkqvUS29VzyY6xQnIRNfj6PSnNKxV/xofmUIIQq5QlHKPtiLZ6r9K5lKz50x6HQpVE4irQi6+GWTYjYT5XIpfIFvlMv0cLWtGjgUIpoWiWgQm7g+sr3fX3+e4YsPza2Dw61Q3uXq6cKq6+LjQyDsurPpI+aB6wZ3itec+sv2v2fXIOpfb3lAAEeMuO58ikMo5bqxD4lR0Idxw0Cu+2gQc/AdDV1HXe0BBF1NXGJ5JLopGl36hQ51d1NUCDzDI9TwkWciFKDbPHdxYUEQREEIey6EEjh7gef5hg89A1IUTGFZhuMFosXicdirJnGIBTOKsixhiahGPJlMmLoqS5KsGaaVyRUK/fm+dCKqw1A6lYhFDQ2aoeqaDJ4XsYRJhOcF6LYSMWLRCIbfwYIiVhSiqLppmTBDJbC2psesdH54aNjOZ1OWGdV1uHhRMx7ViCwTVVU1RVGhL5rxB3RSbto=')))


class BrightXPBarTests(unittest.TestCase):
    def test_high_threshold_consensus_and_conflict(self):
        for values,expected in (
            (['60.27%','60.27%',''],Decimal('60.27')),
            (['60.27%','60.27%','60.21%'],None),
            (['60.27%','',''],None),
            (['6027%','6027%','6027%'],None),
        ):
            with self.subTest(values=values):
                with patch('pytesseract.image_to_string',side_effect=values) as read:
                    self.assertEqual(read_number_ocr(bright_bar_crop(),'percent'),expected)
                    self.assertEqual(read.call_count,3)

    @unittest.skipUnless(shutil.which('tesseract'),'Tesseract not on PATH')
    def test_reported_bright_bar_pixels(self):
        self.assertEqual(read_number(bright_bar_crop(),'percent'),Decimal('60.27'))
