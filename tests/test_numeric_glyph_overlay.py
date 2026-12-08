import unittest
import numpy as np
from numeric_glyph_overlay import isolated_digit_observations,collect_overlay,compare_reward
from paired_glyphs import profile_index
from paired_reward_glyphs import candidate_details
from test_reviewed_06354_1716_foregrounds import cases
from historical_glyph_batch2 import reward_cases

class NumericGlyphOverlayTests(unittest.TestCase):
    def test_only_missing_lower_digit_shape_can_be_proposed(self):
        low=np.ones((9,3),bool);high=low.copy();high[1,1]=False
        lo=np.packbits(low).tobytes();hi=np.packbits(high).tobytes()
        upper={3:{hi:{'8'}}}
        self.assertEqual(isolated_digit_observations(low,high,'8',{},upper),(((3,lo,'8'),),'proposed'))
        for labels,reason in (({'8'},'already_covered'),({'6'},'lower_conflict'),({'6','8'},'lower_conflict')):
            self.assertEqual(isolated_digit_observations(low,high,'8',{3:{lo:labels}},upper),((),reason))
        for labels in ({'6'},{'8','6'},set()):
            self.assertEqual(isolated_digit_observations(low,high,'8',{}, {3:{hi:labels}}),((),'upper_unverified'))
        self.assertEqual(isolated_digit_observations(low,high,'6',{},upper),((),'upper_unverified'))

    def test_boundaries_nesting_and_digit_spacing_are_required(self):
        low=np.ones((9,3),bool);high=low.copy();high[1,1]=False
        upper={3:{np.packbits(high).tobytes():{'8'}}}
        for gap in (1,2,3,4,5):
            blank=np.zeros((9,gap),bool)
            a=np.concatenate((low,blank,low),axis=1);b=np.concatenate((high,blank,high),axis=1)
            proposals,reason=isolated_digit_observations(a,b,'88',{},upper)
            self.assertEqual(reason,'proposed' if gap<=4 else 'digit_spacing')
            self.assertEqual(len(proposals),2 if gap<=4 else 0)
        clipped=high.copy();clipped[:,0]=False
        self.assertEqual(isolated_digit_observations(low,clipped,'8',{},upper),((),'digit_bounds'))
        self.assertEqual(isolated_digit_observations(high,low,'8',{},upper),((),'non_nested'))
        self.assertEqual(isolated_digit_observations(low,high,'08',{},upper),((),'label'))

    def test_captured_digit_experiment_separates_training_and_controls(self):
        rows=[(i,row,event[3]) for i,event,row,_,_ in cases() if event[0]=='adena']
        training=[r for r in rows if r[0] in (1,3,4,6)]
        controls=[r for r in rows if r[0] not in (1,3,4,6)]
        original=profile_index('adena',180,9)
        snapshot={w:{bits:set(labels) for bits,labels in bucket.items()} for w,bucket in original.items()}
        overlay,report=collect_overlay(training)
        self.assertEqual(original,snapshot)
        self.assertEqual(report['conflicting_proposals'],0)
        self.assertTrue(report['added'])
        self.assertTrue(all(a['label'] in '0123456789' and len(a['label'])==1 for a in report['added']))
        for w,bucket in original.items():
            for bits,labels in bucket.items():self.assertEqual(overlay[w][bits],labels)
        outcomes=[]
        for i,row,amount in training+controls:
            before=candidate_details(row,'adena')[0]
            after=compare_reward(row,overlay)[0]
            if i in (2,5,16,25):self.assertEqual(after,before);self.assertEqual(after,(amount,))
            self.assertIn(after,(None,(amount,)))
            outcomes.append((i,before,after))
        print('1716 lower digit training',report,'replay',outcomes)
        for i,row,amount in training:
            others=[r for r in training if r[0]!=i]
            held,held_report=collect_overlay(others)
            self.assertTrue(all(i not in a['sources'] for a in held_report['added']))
            result=compare_reward(row,held)[0]
            self.assertIn(result,(None,(amount,)))
            print('1716 leave-one-row-out',i,result)
        for source,kind,row,expected in reward_cases():
            if kind!='adena':continue
            before=candidate_details(row,kind)[0]
            after=compare_reward(row,overlay)[0]
            self.assertTrue(after==before or after==expected,(source,before,after,expected))
        self.assertEqual(original,snapshot)

    def test_joined_upper_shape_cannot_override_complete_spelling_ambiguity(self):
        digit=np.ones((9,3),bool)
        token=np.concatenate((digit,np.zeros((9,2),bool),digit),axis=1)
        single=np.packbits(digit).tobytes();joined=np.packbits(token).tobytes()
        upper={3:{single:{'8'}},8:{joined:{'86'}}}
        self.assertEqual(isolated_digit_observations(token,token,'88',{},upper),
                         ((),'upper_token_ambiguous'))
        upper[8][joined]={'88'}
        # Identical spelling by different paths is harmless at this
        # training gate; the strict paired reader still rejects it.
        self.assertEqual(isolated_digit_observations(token,token,'88',{},upper),
                         (((3,single,'8'),(3,single,'8')),'proposed'))
