"""0.63.25 reported item-name corruption; text regressions, not pixel training."""
import unittest
from unittest.mock import patch
from chat_style import CUSTOM_COLOURS
from tracker import parse,configured_ocr_rows
from item_quantity import item_name_review_reason
from test_shared_item import rows


class ItemNameGuardTests(unittest.TestCase):
    def test_reported_names_are_quarantined_without_guessing(self):
        for who in ('You have','Hegel has'):
            for name,reason in (('Iron Cre','observed_spelling'),('iron cre','observed_spelling'),
                                ('& Iron Cre','leading_symbol'),('& Iron Ore','leading_symbol')):
                line=f'{who} obtained {name}.'
                self.assertEqual(item_name_review_reason(parse(line)),reason)
        for name in ('Iron Ore','Animal Skin',"Werewolf's Fang",'Recipe: Sword (100%)','Necklace of Anguish Chain','Varnish'):
            self.assertIsNone(item_name_review_reason(parse('You have obtained '+name+'.')))
        self.assertIsNone(item_name_review_reason(parse('You have earned 118 Adena.')))

    def test_three_agreeing_corrupt_reads_remain_review(self):
        _,row=next(rows())
        for name in ('Iron Cre','& Iron Cre','& Iron Ore','8 Iron Cre'):
            for templates in (False,True):
                line='Hegel has obtained '+name+'.'
                with self.subTest(name=name,templates=templates),patch('tracker.tahoma_active',return_value=True),patch('shared_item.item_candidate_details',return_value=(None,'unknown_word')),patch('tracker.single_ocr',return_value=line) as ocr:
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=templates))
                    self.assertEqual(len(result),1)
                    self.assertEqual(result[0][0],'uncertain:item')
                    self.assertEqual(ocr.call_count,3)
                    self.assertIn(line,result[0][1])
                    self.assertNotIn('native pixel candidate:',result[0][1])

    def test_valid_name_still_uses_existing_consensus(self):
        _,row=next(rows())
        for who in ('You have','Hegel has'):
            line=who+' obtained Iron Ore.'
            # The row is an unrelated Thread fixture; isolate the text-only guard.
            with patch('tracker.tahoma_active',return_value=True),patch('shared_item.item_candidate_details',return_value=(None,'unknown_word')),patch('shared_item.partial_item_fields',return_value=None),patch('tracker.single_ocr',return_value=line) as ocr:
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('line',line)])
                self.assertEqual(ocr.call_count,2)

    def test_known_bad_native_recovery_is_also_vetoed(self):
        _,row=next(rows())
        line='You have obtained Iron Cre.'
        candidate=(line,('implicit',('You','Iron Cre',1)))
        with patch('tracker.tahoma_active',return_value=True),patch('shared_item.item_candidate_details',return_value=(candidate,'candidate')),patch('shared_item.strict_item_candidate',return_value=None),patch('shared_item.strict_failure_reason',return_value='name_no_common_segmentation'),patch('tracker.single_ocr',side_effect=[line,'','']):
            out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(out[0][0],'uncertain:item')
        self.assertIn(line,out[0][1])
