import hashlib
import unittest
from itertools import chain,repeat
from unittest.mock import patch
import numpy as np
from yellow_stack_06346_1106_data import cases
from shared_item import (item_candidate_details,strict_stack_checks,
                         paired_personal_stack_details,recover_strict_yellow_stack,
                         strict_yellow_review_hint,shadow_stack_corroboration,
                         _aligned_item_layout)
from paired_glyphs import paired_word_details,profile_index
from glyph_gap_audit import audit_pair
from item_quantity import claim
import small_reward as small


class Yellow1106Tests(unittest.TestCase):
    def test_exact_archive_mask_hashes(self):
        seen=set()
        for source,expected,row,reads,digest in cases():
            self.assertEqual(row.shape,(19,345,3))
            self.assertEqual(len(reads),3)
            self.assertNotIn(source,seen);seen.add(source)
            bits=b''.join(np.packbits(row[:,:,0]>=t).tobytes() for t in (180,195))
            self.assertEqual(hashlib.sha256(bits).hexdigest(),digest)
        self.assertEqual(seen,{2,3,4,5,8,10,11,12})

    def test_native_candidates_recovery_and_word_gaps(self):
        for source,expected,row,reads,_ in cases():
            with self.subTest(source=source):
                pooled,reason=item_candidate_details(row,'adena')
                strict,number=strict_stack_checks(row,'adena',pooled)
                paired,why=paired_personal_stack_details(row,'adena')
                recovered=recover_strict_yellow_stack(row,reads,pooled,strict)
                hint=strict_yellow_review_hint(row,reads)
                self.assertIsNone(recovered)
                if expected[1]=='Adena':
                    self.assertIsNone(paired)
                    self.assertIsNone(hint)
                    actual=small.recognise(row,'adena')
                    self.assertIn(actual,(None,(111,)))
                    print('1106 CASH:',actual)
                    continue
                if paired is not None:self.assertEqual(paired[1],('explicit',expected))
                if hint is not None:self.assertEqual(claim(hint),('explicit',expected))
                if strict is not None:self.assertEqual(claim(strict),('explicit',expected))
                gaps=[]
                layout=_aligned_item_layout(row,'adena')
                reference=['You','have','obtained',str(expected[2]),*expected[1].split()]
                reference[-1]+='.'
                if layout is not None:
                    lo,hi,spans=layout
                    if len(spans)==len(reference):
                        for (a,b),word in zip(spans,reference):
                            observed,detail=paired_word_details(lo[:,a:b],hi[:,a:b],'adena')
                            if observed!=word:
                                gaps.append((word,detail,audit_pair(lo[:,a:b],hi[:,a:b],'adena',word,profile_index)))
                print('1106 YELLOW AUDIT:',source,reason,why,shadow_stack_corroboration(paired,None if paired is None else paired[0],reads),gaps)

    def test_configured_pipeline_preserves_conflicting_loot(self):
        from tracker import configured_ocr_rows,parse
        from chat_style import CUSTOM_COLOURS
        for source,expected,row,reads,_ in cases():
            if expected[1]=='Adena':continue
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=chain(reads,repeat(''))) as ocr:
                outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(outcomes),1)
                self.assertEqual(outcomes[0][0],'uncertain:item')
                self.assertEqual(ocr.call_count,3)
                for read in reads:self.assertIn(read,outcomes[0][1])

    def test_geometry_and_currency_veto(self):
        for source,expected,row,reads,_ in cases():
            edge=row.copy();edge[0,0]=(255,255,0)
            for bad in (edge,np.zeros_like(row)):
                self.assertIsNone(paired_personal_stack_details(bad,'adena')[0])
                self.assertIsNone(recover_strict_yellow_stack(bad,reads))
            cash=('You have earned 111 Adena.',)*3
            self.assertIsNone(recover_strict_yellow_stack(row,cash))
            self.assertIsNone(strict_yellow_review_hint(row,cash))


    def test_cash_word_and_digit_gap_audit(self):
        from chat_native import colour_mask,parts,signature
        source,expected,row,reads,_=next(case for case in cases() if case[0]==10)
        for threshold in (180,195):
            mask=colour_mask(row,'adena',threshold)
            layouts=small.adena_word_layouts(mask)
            gaps=[]
            if len(layouts)==1:
                data=small.small_adena_library(threshold)
                for label,(a,b) in zip(('You','have','earned',None,'Adena.'),layouts[0]):
                    body=mask[:,a:b]
                    tokens=[('w:'+label,signature(body))] if label else [
                        ('d:1',signature(body[:,l:r])) for l,r in parts(body,1)]
                    for key,sig in tokens:
                        labels=sorted(k for k,v in data.items() if sig in v)
                        if labels!=[key]:gaps.append((key,sig,labels))
            print('1106 ADENA AUDIT:',threshold,'layouts',len(layouts),gaps)
        for _,expected,item,_,_ in cases():
            if expected[1]!='Adena':
                self.assertIsNone(small.recognise(item,'adena'))
