"""Provisional explicit item quantity syntax and independent conflict tests."""
import unittest
from unittest.mock import patch
from item_quantity import claim,requires_verification,verified_quantity
from test_item_words import rows,CHAIN
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS

class ItemQuantityTests(unittest.TestCase):
    def test_explicit_quantity_formats_normalise_to_same_event(self):
        reads=['You have obtained 1,234 Iron Ore.',
               'You have obtained Iron Ore (1234).',
               'You have obtained Iron Ore x 1234.']
        event=('item','You','Iron Ore',1234,0)
        self.assertTrue(requires_verification(reads))
        self.assertTrue(verified_quantity(reads,event))
        self.assertFalse(verified_quantity(reads[:2],event))
        for bad in ('You have obtained 123 Iron Ore.','You have obtained Iron Ore.',
                    'You have obtained 1234 Coal.','Other has obtained 1234 Iron Ore.',
                    '', 'You have obtained 12,34 Iron Ore.'):
            self.assertFalse(verified_quantity(reads[:2]+[bad],event))

    def test_malformed_or_double_quantities_never_become_verified(self):
        for text in ('You have obtained 0 Iron Ore.',
                     'You have obtained 02 Iron Ore.',
                     'You have obtained 1,23 Iron Ore.',
                     'You have obtained 2 Iron Ore (3).',
                     'You have obtained Iron Ore x0.',
                     'You have obtained Iron Ore (2',
                     'You have obtained 1000000000 Iron Ore.'):
            with self.subTest(text=text):
                self.assertEqual(claim(text),('invalid',None))
                self.assertTrue(requires_verification([text]))
        self.assertEqual(claim('You have obtained Recipe: Sword (100%).'),('implicit',('You','Recipe: Sword (100%)',1)))
        self.assertEqual(claim('You have obtained 123 Adena.'),('other',None))

    def test_native_singular_pixels_veto_three_identical_stack_claims(self):
        _,row=next(rows())
        text='You have obtained 2 '+CHAIN+'.'
        event=parse(text)
        self.assertEqual(event,('item','You',CHAIN,2,0))
        self.assertTrue(verified_quantity([text]*3,event))
        self.assertFalse(verified_quantity([text]*3,event,row))
        with patch('tracker.single_ocr',return_value=text) as ocr:
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(ocr.call_count,3)
        self.assertEqual(result[0][0],'uncertain:item')

    def test_provisional_text_gate_requires_third_pass_and_keeps_singular(self):
        _,row=next(rows())
        text='You have obtained 2 Iron Ore.'
        # Mock the independent native singular check to exercise text
        # consensus alone. This is not a verified native stack fixture.
        with patch('shared_item.item_candidate_details',return_value=(None,'unknown_word')),patch('item_quantity.verified_quantity',wraps=verified_quantity) as check,patch('item_words.recognise_item_words',return_value=None),patch('chat_native.recognise_wisdom_chain',return_value=False),patch('chat_native.recognise_wisdom_necklace',return_value=False),patch('chat_native.recognise_blue_diamond_recipe',return_value=False),patch('tracker.single_ocr',return_value=text) as ocr:
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('line',text)])
            self.assertEqual(ocr.call_count,3)
        with patch('tracker.single_ocr',side_effect=[text,text,'You have obtained 3 Iron Ore.']) as ocr:
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))[0][0],'uncertain:item')
            self.assertEqual(ocr.call_count,3)
        single='You have obtained '+CHAIN+'.'
        with patch('tracker.single_ocr',return_value=single) as ocr:
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('line',single)])
            self.assertEqual(ocr.call_count,2)

    def test_native_verification_exception_does_not_accept_stack(self):
        _,row=next(rows())
        with patch('tracker.single_ocr',return_value='You have obtained 2 Iron Ore.'),patch('item_words.recognise_item_words',side_effect=RuntimeError('bad verification')),patch('tracker.diagnostic'):
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(result[0][0],'uncertain:item')
