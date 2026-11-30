"""Native shared-glyph item candidates and independent OCR conflict guards."""
import base64
import unittest
import zlib
from unittest.mock import patch

import numpy as np

from chat_style import CUSTOM_COLOURS
from shared_item import item_candidate, agrees, corroborated
from tracker import configured_ocr_rows, parse

# Native historical green masks, with no background or recipient name.
# v0.63.13 Thread and v0.63.16 Suede. Neither name is in item_words.NAMES.
FIXTURES = (
    ("Thread", 19, 349,
     "eJxjYBjGoIGBQQFENzE4MDDxvwCyHHApZVJgYATRLAJAQoADqI4Jp7FMPC7cfE4GbLrPhQ62NzgdlSj4gFNtgJCCCyeDAycLy0QmFyZBBQWPBlxKGTkCmRQ8lVg0Fqh0CikIdAoyueA0lsOpQ1DI84OiK6eK/0SGFo8fkxRwqnUScegU5GDk0uhUcuhgUXLhmIjbZ4xKLB49DgwTXDwFWBwUgW7vxKlWwOCCkgnDA4mHszzapRg5JhQu9sCpdpgCAFbhJI4=",
     "eJxjYBjGoIGBQQFENzE4MDDxvwCyHHApZVJgYATRLAJAQoADqI4Jt7k8Ltx8DgZsus+FDjY3OB2VKPiAU2kAk4ILB4MDIwvLRCYWJkEFBYcGXEoZOQKZFDwVWDQWqHQyKQh0CjC54DSWw6lDUIjxg6Irp4r/RIYWjx+TFHCqdRJx6BTgYOTS6FRy6GBRcuGYiFMpE6MSi0cPMABcPAVYHBSFGFw6caoVMLigZMJwQOLhLI82KUaOCYmLPXCqHaYAANddIrg="),
    ("Suede", 18, 345,
     "eJxjYBiugIOBgQlMK7AwMCjYADFOpUwKDIwgmkUASAgA1QngNlbhiMOGJ8oMSfcKdSQqBJQkKhJwKg0QUnDhYHDoZGGZyOTCIQjEOJUKtAoosUxScOpi8pioxHhiopILbn85dQgKOX5QdOVU8Z/IYOI/0Q6nUhZFF46JAg0CizomqXA0cKlwTMCplIlRicWjx4FhgounEIsDIxDjDANGZl4mZQc+xj7JJR2FCywyCheewGns0AEArwEiLA==",
     "eJxjYBiugIOBgQlMK7AwMCjIADFOpUwKDIwgmkUASAgA1QngMfeIw4YnzAxJ9wp1JCoElCQqEnCqDGBScOFgcGBkYZnIxMIhCMQ4lQq0CiixTGJw6mLymKDE2DFByQG3v5w6BIUYPyi6cqr4T2QQ8Z9oh1Mpi6ILx0SGBoFFHZNUOBq4VDgm4FTKxKjE4tHDwDDBxVOAxYERiHGGASMzL5OyAw9jn+SSjsQFFhmJCztwGjt0AAB3Zx84"),
)


def rows():
    for name,h,w,lo,hi in FIXTURES:
        row = np.zeros((h,w,3), np.uint8)
        for threshold,bits in ((230,lo),(250,hi)):
            mask = np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)), np.uint8),
                                 count=h*w).reshape(h,w).astype(bool)
            row[mask]=(0,threshold,0)
        yield name,row


class SharedItemTests(unittest.TestCase):
    def test_native_items_outside_known_name_list(self):
        from item_words import NAMES
        for name,row in rows():
            with self.subTest(name=name):
                self.assertNotIn(name,NAMES.values())
                line='You have obtained '+name+'.'
                result=item_candidate(row)
                self.assertEqual(result,(line,('implicit',('You',name,1))))
                self.assertTrue(agrees(result,parse(line)))
                self.assertFalse(agrees(result,parse('You have obtained 2 '+name+'.')))
                self.assertIsNone(item_candidate(row[:,26:]))
                self.assertIsNone(item_candidate(np.zeros_like(row)))

    def test_independent_ocr_required_and_conflicts_veto(self):
        for name,row in rows():
            candidate=item_candidate(row)
            line=candidate[0]
            self.assertEqual(corroborated(candidate,['',line,'']),line)
            for reads in (['','',''], [line,'wrong text',''],
                          [line,'Other has obtained '+name+'.',''],
                          [line,'You have obtained 2 '+name+'.',''],
                          [line,'You have obtained Coal.','']):
                self.assertIsNone(corroborated(candidate,reads))

    def test_native_item_recovery_is_experimental_and_stack_conflict_reviews(self):
        for name,row in rows():
            line='You have obtained '+name+'.'
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=[line,'','']):
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',line)])
            with patch('tracker.tahoma_active',return_value=False),patch('tracker.single_ocr',side_effect=[line,'','']):
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))[0][0],'uncertain:item')
            fake='You have obtained 2 '+name+'.'
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=fake) as ocr:
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))[0][0],'uncertain:item')
                self.assertEqual(ocr.call_count,3)
            fake='Other has obtained '+name+'.'
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=fake):
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))[0][0],'uncertain:item')

    def test_explicit_claim_still_requires_all_three_ocr_reads(self):
        # Provisional stack syntax: this is a claim-unit test, not live
        # pixel evidence for any quantity format.
        line='You have obtained 2 Thread.'
        candidate=(line,('explicit',('You','Thread',2)))
        self.assertEqual(corroborated(candidate,[line]*3),line)
        self.assertIsNone(corroborated(candidate,[line,line,'']))
        self.assertIsNone(corroborated(candidate,[line,line,'You have obtained 3 Thread.']))
        other=('Other has obtained Thread.',('implicit',('Other','Thread',1)))
        self.assertIsNone(corroborated(other,[other[0]]*3))
