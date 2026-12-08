import unittest
from unittest.mock import patch
import numpy as np
from paired_glyphs import profile_index
from reviewed_character_overlay import reviewed_intervals,collect,compare
from shared_consumable import strict_shot_token_audit
from contextual_words import personal_item_context_details
from test_reviewed_06354_foregrounds import cases

# Reviewed on the SHA-bound foreground pair, not automatic blank-run
# segmentation. The second o/t in Soulshot touches; omit both.
SOUL=((0,0,6),(1,7,13),(2,14,19),(3,21,22),(4,24,29),(5,30,35),(8,49,50))
GRADE=tuple((i,a,b) for i,(a,b) in enumerate(((0,7),(8,11),(13,20),(22,25),(26,31),(33,38),(40,45),(47,48))))
SKIN=tuple((i,a,b) for i,(a,b) in enumerate(((0,6),(7,12),(13,14),(16,21),(23,24))))
NECKLACE=tuple((i,a,b) for i,(a,b) in enumerate(((0,6),(8,13),(15,19),(21,26),(27,28),(30,35),(37,41),(43,48))))
# Devotion's v has differing end bounds; other characters touch.
DEVOTION=((0,0,7),(1,8,13),(7,42,47))
CHAIN=tuple((i,a,b) for i,(a,b) in enumerate(((0,5),(8,13),(15,20),(22,23),(25,30),(32,33))))

def cohort():
    for source,index,kind,label,row,_,_ in cases():
        if kind=='shot':
            yield (source,index),'consumable',row,'Use Soulshot: D-Grade.',{1:SOUL,2:GRADE}
        elif kind=='item':
            annotations={4:SKIN} if label=='Animal Skin' else {3:NECKLACE,5:DEVOTION,6:CHAIN} if label.startswith('Necklace') else {}
            yield (source,index),'item',row,'You have obtained '+label+'.',annotations

class ReviewedCharacterOverlayTests(unittest.TestCase):
    def test_partial_review_requires_intact_boundaries_and_no_guessed_gaps(self):
        mask=np.zeros((9,9),bool);mask[:,:3]=True;mask[:,4:6]=True;mask[:,7:]=True
        self.assertEqual(reviewed_intervals(mask,mask,'abc',((0,0,3),(2,7,9)))[1],'reviewed')
        for annotations,reason in (
            (((0,0,2),),'touching_ink'),
            (((0,0,3),(1,7,9)),'intervening_ink'),
            (((0,0,3),(0,4,6)),'annotation'),
            (((2,4,6),),'boundary'),
            (((1,0,3),),'boundary'),
            (((1,7,9),),'boundary'),
            (((0,0,3),(2,4,6)),'intervening_ink'),
            (((0,0,3),(1,3,6)),'boundary')):
            self.assertEqual(reviewed_intervals(mask,mask,'abc',annotations),((),reason))
        high=mask.copy();high[:,2]=False
        self.assertEqual(reviewed_intervals(mask,high,'abc',((0,0,3),)),((),'boundary'))

    def test_cross_profile_additions_stay_separate_and_conflicts_veto_pair(self):
        mask=np.ones((9,3),bool)
        geometry=(mask,mask,[(0,3)])
        fixture=[('a','item',None,'A',{0:((0,0,3),)}),
                 ('b','consumable',None,'B',{0:((0,0,3),)})]
        with patch('reviewed_character_overlay.layout',return_value=geometry):
            indexes,report=collect(fixture,base=lambda *args:{})
            self.assertEqual(len(report['added']),4)
            self.assertEqual(report['rejected_observations'],0)
            self.assertEqual(indexes['item',230,9][3][np.packbits(mask).tobytes()],{'A'})
            self.assertEqual(indexes['consumable',230,9][3][np.packbits(mask).tobytes()],{'B'})
            _,report=collect(fixture+[('c','item',None,'B',{0:((0,0,3),)})],base=lambda *args:{})
            self.assertEqual(report['rejected_observations'],2)
            self.assertTrue(all(a['profile']=='consumable' for a in report['added']))
            key=np.packbits(mask).tobytes()
            _,report=collect(fixture[:1],base=lambda p,t,h:{3:{key:{'B'}}} if t==230 else {})
            self.assertEqual(report['added'],[])
            self.assertEqual(report['rejected_observations'],1)

    def test_blue_green_replay_and_source_separated_comparisons(self):
        rows=list(cohort())
        training=[r for r in rows if r[0] not in (('1529',9),('1529',7))]
        saved={key:{w:{k:set(v) for k,v in b.items()} for w,b in profile_index(*key).items()}
               for key in ((p,t,9) for p in ('item','consumable') for t in (230,250))}
        indexes,report=collect(training)
        self.assertTrue(all(r['status']=='reviewed' for r in report['reviews']),report)
        self.assertTrue(report['added'])
        self.assertTrue(all(len(a['label'])==1 for a in report['added']))
        print('06354 blue green exact overlay',report)
        for source,profile,row,transcript,_ in rows:
            before=(strict_shot_token_audit(row)[0] if profile=='consumable' else personal_item_context_details(row)[0])
            expected='Use Soulshot: D Grade.' if profile=='consumable' else ('You',transcript[len('You have obtained '):-1],1)
            after,reason=compare(row,profile,indexes)
            self.assertIn(after,(None,expected))
            if before==expected:self.assertEqual(after,before)
            print('06354 blue green overlay replay',source,profile,before,after,reason)
        for source,profile,row,transcript,_ in training:
            held,report=collect([r for r in training if r[0]!=source])
            self.assertTrue(all(source not in a['sources'] for a in report['added']))
            after,reason=compare(row,profile,held)
            expected='Use Soulshot: D Grade.' if profile=='consumable' else ('You',transcript[len('You have obtained '):-1],1)
            self.assertIn(after,(None,expected))
            print('06354 blue green held row',source,profile,after,reason)
        for key,index in saved.items():self.assertEqual(profile_index(*key),index)
