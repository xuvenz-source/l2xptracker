"""Exact final green/blue audits; do not authorize any new loot or shot."""
import unittest
from unittest.mock import patch
import numpy as np
from bundle_06347_1441_loot import cases
from shared_item import item_candidate_details,_aligned_item_layout
from shared_consumable import candidate_details,_blue_layout
from verified_rewards_06330 import recognise
from paired_glyphs import profile_index
from glyph_gap_audit import audit_pair
from tracker import parse,configured_ocr_rows
from chat_style import CUSTOM_COLOURS


class Final06347LootTests(unittest.TestCase):
    def test_native_profile_audit_and_structural_controls(self):
        for source,kind,line,row,reads in cases():
            with self.subTest(source=source):
                candidate=item_candidate_details(row,'item')[0] if kind=='item' else candidate_details(row)
                if candidate is not None:
                    self.assertEqual(parse(candidate[0]),parse(line))
                exact=recognise(row,kind)
                if exact is not None:self.assertEqual(parse(exact),parse(line))
                layout=_aligned_item_layout(row,'item') if kind=='item' else _blue_layout(row)
                audit=[]
                if layout is not None:
                    low,high,spans=layout[:3]
                    if kind=='item' or spans==layout[3]:
                        words=line.split()
                        self.assertEqual(len(words),len(spans))
                        for word,(a,b) in zip(words,spans):
                            audit.append((word,audit_pair(low[:,a:b],high[:,a:b],
                                       'item' if kind=='item' else 'consumable',word,profile_index)))
                print('1441 LOOT AUDIT:',source,candidate,exact,audit)
                edge=row.copy();edge[0,0]=(0,255,0) if kind=='item' else (0,170,255)
                for bad in (np.zeros_like(row),row[:,::-1],edge,row[:,24:]):
                    self.assertIsNone(recognise(bad,kind))
                    self.assertIsNone(item_candidate_details(bad,'item')[0] if kind=='item' else candidate_details(bad))

    def test_recorded_ocr_conflicts_never_emit_wrong_event(self):
        for source,kind,line,row,reads in cases():
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads):
                outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(outcomes),1)
                outcome,text=outcomes[0]
                if outcome in ('line','template_line'):
                    self.assertEqual(parse(text),parse(line))
                else:
                    self.assertEqual(outcome,'uncertain:'+('item' if kind=='item' else 'consumable'))
                    for vote in reads:self.assertIn(vote,text)
