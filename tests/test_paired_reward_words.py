"""Paired fixed-word verification never approximates digits."""
import unittest
from unittest.mock import patch
import numpy as np
from chat_native import colour_mask,parts,signature
from small_reward import paired_word_match,paired_small_reward,recognise_small_xp_mask,small_xp_library,recognise
from test_small_xp_spacing import rows
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS

def variant():
    # Remove one interior high-threshold pixel, preserving its lower
    # threshold membership. Choose a genuinely unknown word signature.
    for _,row in rows():
        mask=colour_mask(row,'xp',245)
        words=parts(mask,5)
        for idx,label in ((1,'have'),(2,'acquired')):
            a,b=words[idx]
            for y,x in zip(*np.where(mask[:,a:b])):
                changed=row.copy();changed[y,a+x]=(235,0,235)
                high=colour_mask(changed,'xp',245)
                if parts(high,5)!=words:continue
                if signature(high[:,a:b]) in small_xp_library(245).get('w:'+label,()):continue
                if paired_small_reward(changed,'xp')==(292,11):
                    return changed,(y,a+x)
    raise AssertionError('No suitable paired-word variant')

class PairedWordTests(unittest.TestCase):
    def test_exact_anchor_required_and_competing_word_rejected(self):
        a=('9x25',0b11100);b=('9x25',0b11101)
        lib={'w:have':{a}}
        self.assertEqual(paired_word_match((a,b),('have',),(lib,lib)),'have')
        self.assertIsNone(paired_word_match((b,b),('have',),(lib,lib)))
        self.assertIsNone(paired_word_match((a,('9x25',0b10011)),('have',),(lib,lib)))
        self.assertIsNone(paired_word_match((a,b),('have',),(lib,{'w:have':{a},'w:other':{b}})))
        self.assertIsNone(paired_word_match((('9x12',4),('9x12',5)),('XP',),({'w:XP':{('9x12',4)}},)*2))

    def test_pixel_variant_recovers_full_reward_and_bypasses_ocr(self):
        row,_=variant()
        self.assertEqual(recognise_small_xp_mask(colour_mask(row,'xp',235),235),(292,11))
        self.assertIsNone(recognise_small_xp_mask(colour_mask(row,'xp',245),245))
        self.assertEqual(paired_small_reward(row,'xp'),(292,11))
        self.assertEqual(recognise(row,'xp'),(292,11))
        with patch('tracker.single_ocr',side_effect=AssertionError('verified row should bypass OCR')):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line','You have acquired 292 XP and 11 SP.')])

    def test_paired_path_cannot_override_ambiguous_digits_or_clipping(self):
        row,_=variant()
        data={t:{k:set(v) for k,v in small_xp_library(t).items()} for t in (235,245)}
        for lib in data.values():lib.setdefault('d:0',set()).update(lib['d:9'])
        with patch('small_reward.small_xp_library',side_effect=lambda t:data[t]):
            self.assertIsNone(paired_small_reward(row,'xp'))
        self.assertIsNone(paired_small_reward(row[:,26:],'xp'))
        mask=colour_mask(row,'xp',235);a,b=parts(mask,5)[2]
        row[:,a:b]=0
        self.assertIsNone(paired_small_reward(row,'xp'))
