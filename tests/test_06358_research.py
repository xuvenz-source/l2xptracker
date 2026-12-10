import unittest
from unittest.mock import patch
import numpy as np
from target_glyphs import TargetGlyphProfile,prepared_name
from target_name_geometry import name_layout
from target_bar_audit import inspect_bar,inspect_red_geometry,REGION
from reward_digit_audit import inspect_mask
from loot_word_audit import inspect_words
from vital_disagreement_audit import compare_report

def target(height=8):
    rgb=np.zeros((18,40,3),np.uint8)
    rgb[3:3+height,5:7]=255
    rgb[3:3+height,8]=255
    rgb[3:3+height,9]=255
    rgb[4,9]=0
    return rgb

class TargetHeightTests(unittest.TestCase):
    def test_isolated_training_does_not_promote_reviewed_baseline(self):
        rgb=target()
        self.assertEqual(prepared_name(rgb)[0].shape,(8,4+1))
        self.assertEqual(name_layout(rgb)[1],'unreviewed_height')
        profile=TargetGlyphProfile()
        self.assertIsNone(profile.read(rgb))
        self.assertTrue(profile.learn(rgb,'Ab',[('A',0,2),('b',3,5)]))
        self.assertEqual(profile.read(rgb),'Ab')
        self.assertIsNone(profile.read(target(10)))
        self.assertFalse(profile.lookup('target',160,10))
        self.assertTrue(profile.lookup('target',160,8))
        self.assertTrue(profile.learn(rgb,'Ac',[('A',0,2),('c',3,5)]))
        self.assertIsNone(profile.read(rgb))

    def test_word_training_and_threshold_bounds(self):
        rgb=target()
        rgb[3:11,14:16]=255
        profile=TargetGlyphProfile()
        self.assertTrue(profile.learn_words(rgb,'Ab A',{0:[('A',0,2),('b',3,5)]}))
        self.assertEqual(profile.read(rgb),'Ab A')
        rgb[3,5:10]=0
        rgb[3,14:16]=180
        self.assertIsNone(prepared_name(rgb))

    def test_bar_negative_control_is_never_name_gated_presence(self):
        frame=np.zeros((45,160,3),np.uint8)
        frame[27:31,6:106,0]=255
        self.assertEqual(inspect_red_geometry(frame,REGION)['columns'],100)
        self.assertEqual(inspect_bar(frame,REGION)['status'],'name_unavailable')
        frame[28,50,0]=0
        self.assertEqual(inspect_red_geometry(frame,REGION)['status'],'inconsistent_red_geometry')
        frame[:]=0
        self.assertEqual(inspect_red_geometry(frame,REGION)['status'],'no_red_witness')

class RewardAuditTests(unittest.TestCase):
    def test_reports_sp_even_when_context_unknown(self):
        mask=np.zeros((18,90),bool)
        for start in (2,12,22,32,42,52,62,72):
            mask[3:12,start:start+2]=True
        mask[12:15,22]=True
        mask[3:12,65:67]=True
        # Two SP digits: one blank column, five-column following word gap.
        from chat_native import signature
        sig=signature(mask[:,62:64])
        with patch('reward_digit_audit.small_xp_library',return_value={'d:8':{sig},'d:2':{sig}}):
            result=inspect_mask(mask,'xp',235)
        self.assertEqual(result['status'],'inspected')
        self.assertTrue(any(not x['matches'] for x in result['context']))
        self.assertEqual([f['field'] for f in result['fields']],['xp','sp'])
        self.assertEqual(result['fields'][1]['digits'][0]['status'],'ambiguous')
        self.assertIsNone(result['fields'][1]['exact_text'])

    def test_bad_geometry_does_not_extract_numbers(self):
        self.assertEqual(inspect_mask(np.zeros((18,40),bool),'adena',180)['status'],'glyph_height')

class LootAuditTests(unittest.TestCase):
    def test_unknown_words_remain_partial_and_grade_not_inferred(self):
        row=np.zeros((18,40,3),np.uint8)
        row[3:12,3:5,1:]=255
        row[3:12,10:12,1:]=255
        with patch('loot_word_audit.paired_word_details',side_effect=[('Use','verified'),(None,'no_common_segmentation')]):
            report=inspect_words(row,'consumable')
        self.assertEqual(report['status'],'inspected')
        self.assertEqual(report['words'][0]['character_candidate'],'Use')
        self.assertIsNone(report['words'][1]['character_candidate'])
        self.assertNotIn('event',report)

class VitalAuditTests(unittest.TestCase):
    def test_disagreement_not_resolved_by_choosing_matching_fill(self):
        report={'profiles':[{'profile':'production','candidate_fraction':.5,'geometry_reason':'ok'},
                            {'profile':'moderate','candidate_fraction':.8,'geometry_reason':'ok'},
                            {'profile':'relaxed','candidate_fraction':None,'geometry_reason':'missing'}]}
        result=compare_report(report,['50/100','80/100','80/100','bad'],expected=(50,100))
        self.assertEqual(result['status'],'numeric_conflict')
        self.assertEqual(result['invalid_votes'],1)
        self.assertEqual([p['reviewed_agreement'] for p in result['comparisons']],[True,False,None])
        self.assertEqual(len(result['comparisons'][0]['numeric_comparisons']),2)
        self.assertNotIn('corrected_pair',result)
        with self.assertRaises(ValueError):compare_report(report,expected=(101,100))

if __name__=='__main__':unittest.main()
