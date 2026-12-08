import unittest
import numpy as np
from unittest.mock import patch
from paired_glyphs import profile_index
from yellow_name_overlay import reviewed_name_observations,build_name_overlay,compare_name
from test_reviewed_06354_1716_foregrounds import cases

# Original same-column intervals read from the captured threshold masks.
# The r in Cross contains an internal blank column; it is one glyph.
RED=((0,6),(7,12),(14,19))
CROSS=((0,6),(8,11),(12,18),(19,24),(25,30))
BADGE=((0,6),(7,12),(14,19),(21,26),(28,33),(35,36))
BLUE=((0,6),(7,8),(10,15),(17,22))

class YellowNameOverlayTests(unittest.TestCase):
    def test_exact_review_intervals_cover_name_ink(self):
        for i,event,row,_,_ in cases():
            if i not in (7,12,13,15):continue
            annotations={1:CROSS,2:BADGE}
            if i in (7,12):annotations[0]=RED
            elif i==13:annotations[0]=BLUE
            observations,reason=reviewed_name_observations(row,event[2],annotations)
            self.assertEqual(reason,'reviewed')
            self.assertEqual(''.join(v[0] for v in observations),
                ('Red' if i in (7,12) else 'Blue' if i==13 else '')+'CrossBadge.')
            self.assertTrue(all(len(lo)==len(hi)==(12*w+7)//8 for _,w,lo,hi in observations))
            wrong=dict(annotations);wrong[2]=BADGE[:-1]
            self.assertEqual(reviewed_name_observations(row,event[2],wrong),((),'annotation'))
            wrong=dict(annotations);wrong[1]=((0,5),)+CROSS[1:]
            self.assertNotEqual(reviewed_name_observations(row,event[2],wrong)[1],'reviewed')

    def test_known_and_cross_observation_conflicts_are_quarantined(self):
        lo=b'low';hi=b'high'
        def base(p,t,h):
            return {3:{lo:{'R'}}} if t==180 else {}
        cases=[(1,None,'Red',{}),(2,None,'Blue',{})]
        with patch('yellow_name_overlay.reviewed_name_observations',side_effect=[
                ((('R',3,lo,hi),),'reviewed'),((('B',3,lo,hi),),'reviewed')]):
            indexes,report=build_name_overlay(cases,base=base)
        self.assertEqual(indexes[180],{3:{lo:{'R'}}})
        self.assertEqual(indexes[195],{})
        self.assertEqual(report['rejected_observations'],2)
        self.assertEqual(report['added'],[])
        with patch('yellow_name_overlay.reviewed_name_observations',return_value=((('B',3,lo,hi),),'reviewed')):
            indexes,report=build_name_overlay(cases[:1],base=base)
        self.assertEqual(report['rejected_observations'],1)
        self.assertEqual(indexes[195],{})

    def test_red_badge_training_and_held_colour_comparison(self):
        rows=[(i,event,row) for i,event,row,_,_ in cases() if i in (7,12,13,15)]
        snapshots={t:{w:{k:set(v) for k,v in bucket.items()} for w,bucket in profile_index('adena',t,12).items()} for t in (180,195)}
        training=[(i,row,event[2],{0:RED,1:CROSS,2:BADGE}) for i,event,row in rows if i in (7,12)]
        held=[(i,row,event[2],{**({0:BLUE} if i==13 else {}),1:CROSS,2:BADGE}) for i,event,row in rows if i in (13,15)]
        for name,source in (('red_only',training),('all_annotated',training+held)):
            indexes,report=build_name_overlay(source)
            self.assertTrue(report['added'])
            self.assertTrue(all(len(a['label'])==1 for a in report['added']))
            self.assertTrue(all(r['reason']=='reviewed' for r in report['reviews']))
            print('1716 yellow name overlay',name,report)
            for i,event,row in rows:
                expected=tuple(event[1:4])
                for alternate in (False,True):
                    value,reason=compare_name(row,indexes,alternate_prefix=alternate)
                    self.assertIn(value,(None,expected))
                    print('1716 yellow name replay',name,i,alternate,value is not None,reason)
        for t in (180,195):
            self.assertEqual(profile_index('adena',t,12),snapshots[t])
