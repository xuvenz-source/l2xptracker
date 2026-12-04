"""Comparison-only reward composition from verified single-glyph masks."""
import unittest
from unittest.mock import patch
import numpy as np
from paired_glyphs import profile_index,paired_word,THRESHOLDS
from paired_reward_glyphs import candidate_details,candidate
from test_chat_glyphs import FIXTURES,mask

def compatible_character(profile,label,h):
    """Find a unique exact normalized pair for synthetic recombination."""
    a,b=(profile_index(profile,t,h) for t in THRESHOLDS[profile])
    for w in sorted(a.keys() & b.keys()):
        for lo,labels in a[w].items():
            if labels!={label}:continue
            for hi,labels2 in b[w].items():
                if labels2!={label}:continue
                if int.from_bytes(hi,'big') & ~int.from_bytes(lo,'big'):continue
                low,high=mask(lo.hex(),h,w),mask(hi.hex(),h,w)
                if paired_word(low,high,profile)==label:return low,high
    raise AssertionError('Missing paired character '+profile+':'+label)

def synthetic_adena(amount,*,digit_gap=2,word_gap=6):
    # Synthetic recombination, not a newly captured game line.
    chunks=[[],[]]
    words=('You','have','earned',amount,'Adena.')
    for i,word in enumerate(words):
        if i:
            for group in chunks:group.append(np.zeros((9,word_gap),bool))
        for j,label in enumerate(word):
            if j:
                for group in chunks:group.append(np.zeros((9,digit_gap if i==3 else 2),bool))
            for group,glyph in zip(chunks,compatible_character('adena',label,9)):
                group.append(glyph)
    low,high=(np.concatenate(group,axis=1) for group in chunks)
    row=np.zeros((17,low.shape[1]+8,3),np.uint8)
    body=row[4:13,4:-4]
    body[low]=(180,180,0);body[high]=(255,255,0)
    return row

class PairedRewardGlyphTests(unittest.TestCase):
    def test_arbitrary_adena_quantities_without_full_line_witnesses(self):
        for text in ('9081726','54321','7'):
            with self.subTest(text=text):
                row=synthetic_adena(text)
                self.assertEqual(candidate_details(row,'adena'),((int(text),),'candidate'))
                self.assertIsNone(candidate(row,'xp'))
                self.assertIsNone(candidate(row[:,5:],'adena'))
                bad=row.copy();bad[0,4]=(255,255,0)
                self.assertEqual(candidate_details(bad,'adena'),(None,'edge_pixels'))
        for text in ('0','01','12345678'):
            self.assertEqual(candidate_details(synthetic_adena(text),'adena'),(None,'grammar'))

    def test_magenta_profile_uses_independent_threshold_indexes(self):
        profile,label,h,w,lo,hi=FIXTURES[0]
        a,b=mask(lo,h,w),mask(hi,h,w)
        # The actual word may abstain under the stricter profile; never
        # substitute a pooled spelling for a failed same-colour match.
        result=paired_word(a,b,profile)
        self.assertIn(result,(None,label))
        from chat_glyph_data import GLYPHS_06344
        _,_,_,h,w,lo,hi=next(x for x in GLYPHS_06344 if x[1:3]==('xp','6'))
        self.assertEqual(paired_word(mask(lo,h,w),mask(hi,h,w),'xp'),'6')

    def test_candidate_is_non_authorizing_and_rejects_unknown_word(self):
        row=synthetic_adena('123')
        with patch('paired_reward_glyphs.paired_word_details',return_value=(None,'no_common_segmentation')):
            self.assertEqual(candidate_details(row,'adena'),(None,'context_no_common_segmentation'))
        self.assertEqual(candidate_details(row,'item'),(None,'unsupported_profile'))
        self.assertEqual(candidate_details(np.zeros((17,100,3),np.uint8),'adena'),(None,'glyph_height'))

    def test_replay_reports_observations_and_synthetic_rewards_separately(self):
        from benchmark_recognition import glyph_composition_replay
        report=glyph_composition_replay(1)
        self.assertGreater(report['observed_characters']['cases'],0)
        self.assertEqual(report['captured_words']['cases'],len(FIXTURES))
        self.assertGreater(report['captured_rewards']['cases'],0)
        synthetic=report['synthetic_rewards']
        self.assertEqual(synthetic['cases'],7)
        self.assertEqual(synthetic['outcomes']['paired'],{'correct':4,'correct_reject':3})

    def test_observed_wider_numeric_spacing_is_scoped_to_numeric_words(self):
        from paired_glyphs import paired_word_details
        low,high=compatible_character('adena','1',9)
        gap=np.zeros((9,4),bool)
        a=np.concatenate((low,gap,low),axis=1);b=np.concatenate((high,gap,high),axis=1)
        self.assertIsNone(paired_word(a,b,'adena'))
        self.assertEqual(paired_word_details(a,b,'adena',max_gap=4),('11','verified'))
        self.assertIsNone(paired_word(a,b,'adena')) # distinct cache keys
        self.assertEqual(candidate_details(synthetic_adena('1174',digit_gap=4),'adena'),((1174,),'candidate'))
        self.assertEqual(candidate_details(synthetic_adena('1174',word_gap=4),'adena'),((1174,),'candidate'))
        self.assertIsNone(candidate(synthetic_adena('1174',digit_gap=5),'adena'))
        self.assertIsNone(candidate(synthetic_adena('1174',digit_gap=4,word_gap=4),'adena'))
        self.assertEqual(paired_word_details(a,b,'adena',max_gap=5),(None,'geometry'))

    def test_historical_xp_four_blank_numeric_gap_is_not_a_word_boundary(self):
        from chat_native import colour_mask
        from paired_reward_glyphs import word_layouts
        from test_small_xp_spacing import rows
        for _,row in rows():
            layouts=[word_layouts(colour_mask(row,'xp',threshold),'xp') for threshold in (235,245)]
            self.assertEqual(len(layouts[0]),1)
            self.assertEqual(layouts[0],layouts[1])
            self.assertEqual(len(layouts[0][0]),8)
            result,reason=candidate_details(row,'xp')
            self.assertIn(result,(None,(292,11)))
            self.assertNotIn(reason,('word_layout','ambiguous_word_layout','word_bounds'))

    def test_token_audit_continues_after_unreadable_context_without_authority(self):
        from paired_reward_glyphs import audit_reward_tokens
        from benchmark_recognition import reward_token_replay
        row=synthetic_adena('123')
        expected=('You','have','earned','123','Adena.')
        results=[(None,'no_common_segmentation'),('have','verified'),
                 ('earned','verified'),('128','verified'),('Adena.','verified')]
        with patch('paired_reward_glyphs.paired_word_details',side_effect=results) as decode:
            self.assertEqual(candidate_details(row,'adena'),(None,'context_no_common_segmentation'))
            self.assertEqual(decode.call_count,1)
        with patch('paired_reward_glyphs.paired_word_details',side_effect=results) as decode:
            self.assertEqual(audit_reward_tokens(row,'adena'),(tuple(results),'layout_verified'))
            self.assertEqual(decode.call_count,5)
            self.assertEqual([c.kwargs['max_gap'] for c in decode.call_args_list],[3,3,3,4,3])
        clipped=row.copy();clipped[0,4]=(255,255,0)
        with patch('paired_reward_glyphs.paired_word_details',side_effect=results) as decode:
            report=reward_token_replay([(row,'adena',expected),(clipped,'adena',expected)])['adena']
            self.assertEqual(decode.call_count,5)
        self.assertEqual(report['rows'],2)
        self.assertEqual(report['layout_eligible'],1)
        self.assertEqual(report['geometry_reasons'],{'layout_verified':1,'edge_pixels':1})
        self.assertEqual(report['positions']['0']['outcomes'],{'abstain':1})
        self.assertEqual(report['positions']['3']['outcomes'],{'wrong':1})
        self.assertEqual(report['positions']['4']['outcomes'],{'correct':1})

    def test_token_audit_retains_source_cohorts_and_denominators(self):
        from benchmark_recognition import captured_reward_token_replay
        report=captured_reward_token_replay()
        self.assertEqual(report['small_06311']['xp']['rows'],5)
        self.assertEqual(report['witnesses_06330']['xp']['rows'],3)
        self.assertEqual(report['witnesses_06330']['adena']['rows'],3)
        self.assertEqual(report['witnesses_06344']['adena']['rows'],2)
        for cohort in ('small_06311','witnesses_06330','witnesses_06344'):
            for stats in report[cohort].values():
                self.assertEqual(sum(stats['geometry_reasons'].values()),stats['rows'])
                for position in stats['positions'].values():
                    self.assertEqual(sum(position['outcomes'].values()),stats['layout_eligible'])
                    self.assertEqual(sum(position['reasons'].values()),stats['layout_eligible'])
