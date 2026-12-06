"""Green personal singular loot review audit; no new recognition authority."""
import unittest
import numpy as np
from unittest.mock import patch
from bundle_06347_1328_green import cases
from shared_item import item_candidate_details,strict_item_candidate,partial_item_fields,_aligned_item_layout
from paired_glyphs import paired_word_details
from item_quantity import claim

class Green1328Tests(unittest.TestCase):
    def test_recorded_candidate_and_strict_word_audit(self):
        for source,expected,row,reads in cases():
            with self.subTest(source=source):
                candidate,reason=item_candidate_details(row,'item')
                if candidate is not None:self.assertEqual(candidate[1],('implicit',expected))
                strict=strict_item_candidate(row,'item',candidate)
                if strict is not None:self.assertEqual(claim(strict),('implicit',expected))
                layout=_aligned_item_layout(row,'item')
                words=[]
                if layout is not None:
                    low,high,spans=layout
                    for a,b in spans:
                        words.append(paired_word_details(low[:,a:b],high[:,a:b],'item'))
                print('1328 GREEN AUDIT:',source,reason,strict,partial_item_fields(row,'item'),words)
                for bad in (np.zeros_like(row),row[:,24:],row[:,::-1],row[:,:,[1,0,2]]):
                    self.assertIsNone(item_candidate_details(bad,'item')[0])

    def test_configured_pipeline_retains_conflicting_votes_and_correct_control(self):
        from tracker import configured_ocr_rows,parse
        from chat_style import CUSTOM_COLOURS
        for source,expected,row,reads in cases():
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads):
                outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(outcomes),1)
                kind,text=outcomes[0]
                if source in (5,6):
                    self.assertEqual(kind,'uncertain:item')
                    for raw in reads:self.assertIn(raw,text)
                else:
                    self.assertIn(kind,('line','template_line'))
                    self.assertEqual(parse(text)[:4],('item',*expected))
