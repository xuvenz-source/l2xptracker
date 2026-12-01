"""Stack shadow verification: real native masks and non-authorizing diagnostics."""
import unittest
from unittest.mock import patch

from chat_style import CUSTOM_COLOURS
from shared_item import (item_candidate,strict_stack_candidate,strict_stack_number,
                         shadow_ocr_outcome,shadow_number_outcome,strict_stack_checks)
from tracker import configured_ocr_rows
from test_yellow_stack_06319 import rows as yellow_rows
from test_arrow_shot_06319 import ARROW,row_from_masks


def stacks():
    _,line,row=list(yellow_rows())[1]
    yield line,3,row
    yield 'You have obtained 36 Wooden Arrow.',36,row_from_masks(ARROW,False)


class StackShadowTests(unittest.TestCase):
    def test_real_native_numeric_tokens(self):
        for line,quantity,row in stacks():
            with self.subTest(quantity=quantity):
                candidate=item_candidate(row,'adena')
                self.assertEqual(candidate[0],line)
                self.assertEqual(strict_stack_number(row,'adena',candidate),quantity)
                self.assertIsNone(strict_stack_number(row[:,30:],'adena',candidate))
                self.assertIsNone(strict_stack_number(row,'item',candidate))
                damaged=row.copy();damaged[-1,120]=(255,255,0)
                self.assertIsNone(strict_stack_number(damaged,'adena',candidate))
                # The full-message verifier is stricter than the numeric one.
                self.assertIn(strict_stack_candidate(row,'adena',candidate),(None,line))
                fake=line.replace(str(quantity),str(quantity+1),1)
                wrong=(fake,('explicit',('You',candidate[1][1][1],quantity+1)))
                self.assertIsNone(strict_stack_number(row,'adena',wrong))

    def test_strict_stack_grammar_and_claim_consistency(self):
        line,_,row=next(stacks())
        for candidate in (
            ('You have obtained Animal Bone.',('implicit',('You','Animal Bone',1))),
            ('You have obtained 1 Animal Bone.',('explicit',('You','Animal Bone',1))),
            ('You have obtained Animal Bone x3.',('explicit',('You','Animal Bone',3))),
            ('You have obtained 03 Animal Bone.',('explicit',('You','Animal Bone',3))),
            ('Other has obtained 3 Animal Bone.',('explicit',('Other','Animal Bone',3))),
            ('You have obtained 3 Adena.',('explicit',('You','Adena',3))),
            (line,('explicit',('You','Animal Bone',4))),
        ):
            self.assertIsNone(strict_stack_candidate(row,'adena',candidate))
            self.assertIsNone(strict_stack_number(row,'adena',candidate))
        # Exercise the full-message shadow's positive branch, independent
        # of any gaps in colour-specific evidence for surrounding words.
        candidate=item_candidate(row,'adena')
        with patch('paired_glyphs.paired_word',side_effect=line.split()):
            self.assertEqual(strict_stack_candidate(row,'adena',candidate),line)

    def test_ocr_conflict_categories(self):
        line,_,row=next(stacks())
        candidate=item_candidate(row,'adena')
        cases=(
            ([line]*3,'agree','agree'),
            ([line]*2,'incomplete','incomplete'),
            (['']*3,'unreadable','incomplete'),
            ([line,'',line],'incomplete','incomplete'),
            ([line,'You have obtained 3 Animai Bone.',line],'name','agree'),
            ([line,'You have obtained 2 Animal Bone.',line],'quantity','conflict'),
            ([line,'You have obtained Animal Bone.',line],'quantity','conflict'),
            ([line,'Other has obtained 3 Animal Bone.',line],'recipient','conflict'),
            ([line,'You have obtained 03 Animal Bone.',line],'malformed_quantity','conflict'),
            ([line,'You have obtained 3 Adena.',line],'currency','incomplete'),
        )
        for reads,full,numeric in cases:
            self.assertEqual(shadow_ocr_outcome(candidate,reads),full)
            self.assertEqual(shadow_number_outcome(candidate,reads),numeric)
        singular=('You have earned Wolf Pelt.',('implicit',('You','Wolf Pelt',1)))
        self.assertEqual(shadow_ocr_outcome(singular,['You have earned Wolf Pelt.']*2),'agree')
        self.assertEqual(shadow_ocr_outcome(singular,['You have earned Wolf Pelt.','You have earned 1 Wolf Pelt.']),'quantity')

    def test_stack_shadow_never_changes_review_or_three_read_gate(self):
        for line,quantity,row in stacks():
            for ocr_text,expected in ((line,'agree'),(line.replace(str(quantity),str(quantity+1),1),'conflict')):
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=ocr_text) as ocr,patch('experimental_tahoma.count') as count:
                    out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(ocr.call_count,3)
                self.assertEqual(len(out),1)
                if expected=='agree':self.assertEqual(out,[('line',line)])
                else:self.assertTrue(out[0][0].startswith('uncertain'))
                count.assert_any_call('shared_stack_number_candidate')
                count.assert_any_call('shared_stack_number_ocr_'+expected)

    def test_combined_checks_bind_candidate_to_current_image(self):
        for line,quantity,row in stacks():
            candidate=item_candidate(row,'adena')
            with patch('shared_item._strict_layout',wraps=__import__('shared_item')._strict_layout) as layout:
                full,number=strict_stack_checks(row,'adena',candidate)
            self.assertEqual(layout.call_count,1)
            self.assertEqual(number,quantity)
            self.assertEqual(full,strict_stack_candidate(row,'adena',candidate))
            name=candidate[1][1][1]
            other='Animal Bone' if name=='Wooden Arrow' else 'Wooden Arrow'
            wrong=(line.replace(name,other),('explicit',('You',other,quantity)))
            self.assertEqual(strict_stack_checks(row,'adena',wrong),(None,None))
            self.assertEqual(strict_stack_checks(row[:,30:],'adena',candidate),(None,None))
