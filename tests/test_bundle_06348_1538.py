"""Exact observed shot punctuation, not OCR letter repair or a new grade."""
import unittest
from unittest.mock import patch
from consumable_costs import canonical_shot_name,key,clean_prices
from tracker import parse,configured_ocr_rows
from chat_style import CUSTOM_COLOURS
from bundle_06348_1538_data import cases
from shared_consumable import _blue_layout
from paired_glyphs import profile_index
from glyph_gap_audit import audit_pair

class Snapshot1538Tests(unittest.TestCase):
    def test_observed_punctuation_canonicalizes_and_prices_separately(self):
        for raw,canonical in (('Spiritshot: No-Grade','Spiritshot: No Grade'),
                              ('Blessed Spiritshot - No Grade','Blessed Spiritshot: No Grade')):
            self.assertEqual(canonical_shot_name(raw),canonical)
            self.assertEqual(parse('Use '+raw+'.'),('consumable','You',canonical,1,0))
            self.assertEqual(key(raw),key(canonical))
        self.assertEqual(clean_prices({'Spiritshot: No-Grade':'5','Blessed Spiritshot - No Grade':'17'}),
                         {'spiritshot: no grade':'5','blessed spiritshot: no grade':'17'})
        for raw in ('Spiritshot: Ho-Grade','Spiritshot: Nio-Grade','Blessed Spiritshot - io Grade',
                    'Blessed Spiritshot - Noe Grade','Blessed Spiritshot - We Grade',
                    'Blessed Spiritshot - D Grade','Spiritshot: No-Grade extra'):
            self.assertIsNone(canonical_shot_name(raw))
            self.assertIsNone(parse('Use '+raw+'.'))

    def test_recorded_shot_votes_and_native_gap_audit(self):
        accepted=[]
        for source,kind,line,row,reads in cases():
            if kind!='shot':continue
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads):
                outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(outcomes),1)
                outcome,text=outcomes[0]
                if source in (1,4,6,11,15):
                    self.assertIn(outcome,('line','template_line'))
                    self.assertEqual(parse(text),parse(line))
                    accepted.append(source)
                else:
                    self.assertEqual(outcome,'uncertain:consumable')
                layout=_blue_layout(row)
                audit=[]
                if layout is not None:
                    lo,hi,spans,other=layout
                    # Dash separators can be a distinct glyph span; only
                    # audit aligned actual word geometry.
                    if spans==other and len(spans)==len(line.split()):
                        audit=[(word,audit_pair(lo[:,a:b],hi[:,a:b],'consumable',word,profile_index))
                               for (a,b),word in zip(spans,line.split())]
                print('1538 SHOT AUDIT:',source,outcome,audit)
        self.assertEqual(accepted,[1,4,6,11,15])

    def test_conflicting_valid_grade_does_not_become_no_grade(self):
        row=next(cases())[3]
        for third in ('Use Spiritshot: D Grade.','Use Blessed Spiritshot - No Grade.'):
            with patch('tracker.tahoma_active',return_value=False),patch('tracker.single_ocr',side_effect=(third,'Use Spiritshot: No-Grade.','Use Spiritshot: No-Grade.')):
                outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))
                self.assertEqual(len(outcomes),1)
                self.assertEqual(outcomes[0][0],'uncertain:consumable')
