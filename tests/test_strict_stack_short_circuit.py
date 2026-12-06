import unittest
from unittest.mock import patch
import numpy as np
from shared_item import strict_stack_checks


class StrictStackShortCircuitTests(unittest.TestCase):
    def check(self,paired,expected,calls,pooled=None):
        line='You have obtained 48 Wooden Arrow.'
        candidate=(line,('explicit',('You','Wooden Arrow',48)))
        words=line.split()
        spans=[(i,i+1) for i in range(len(words))]
        low=np.ones((9,len(words)),bool);high=low.copy()
        original=[word for word in words for _ in range(2)]
        with patch('shared_item._strict_layout',return_value=(low,high,spans,words)),patch('shared_item.decode_word',side_effect=original if pooled is None else pooled),patch('paired_glyphs.paired_word',side_effect=paired) as read:
            self.assertEqual(strict_stack_checks(None,'adena',candidate),expected)
            self.assertEqual(read.call_count,calls)

    def test_failed_amount_skips_all_strict_context(self):
        self.check([None],(None,None),1)
        self.check(['46'],(None,None),1)

    def test_verified_amount_survives_first_context_failure(self):
        self.check(['48',None],(None,48),2)
        self.check(['48','You','have','obtained','Wooden',None],(None,48),6)

    def test_complete_strict_claim_preserves_all_words(self):
        self.check(['48','You','have','obtained','Wooden','Arrow.'],('You have obtained 48 Wooden Arrow.',48),6)

    def test_pooled_candidate_rebinding_still_precedes_any_strict_read(self):
        self.check([],(None,None),0,pooled=['You','You','has'])
