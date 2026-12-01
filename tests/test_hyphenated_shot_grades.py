"""Hyphenated grade review regression from the 0.63.19 screenshot."""
import unittest
from collections import Counter
from decimal import Decimal
from unittest.mock import patch

import numpy as np
from chat_style import CUSTOM_COLOURS
from consumable_costs import key, clean_prices, cost_report
from review import ReviewQueue, correction_message
from tracker import parse, configured_ocr_rows, recover_no_grade_soulshot


class HyphenatedGradeTests(unittest.TestCase):
    def test_known_grades_normalize_both_spellings(self):
        for shot in ('Soulshot','Spiritshot','Blessed Spiritshot','Blessed Soulshot'):
            for grade in 'DCSBA':
                expected=('consumable','You',f'{shot}: {grade} Grade',1,0)
                for separator in ('-',' ',' - '):
                    for prefix in ('Use','You have used'):
                        self.assertEqual(parse(f'{prefix} {shot}: {grade}{separator}Grade.'),expected)
        self.assertEqual(parse('Use Soulshot: No Grade.'),('consumable','You','Soulshot: No Grade',1,0))
        self.assertEqual(parse('Use Healing Potion.'),('consumable','You','Healing Potion',1,0))

    def test_review_approval_records_once(self):
        queue=ReviewQueue()
        r=queue.add('t','Use Soulshot: O-Grade, [colour OCR: Use Soulshot: O-Grade, | Use Soulshot: 0-Grade,]',category='consumable')
        events=[];totals=Counter()
        for bad in ('O-Grade','0-Grade','X-Grade','D--Grade'):
            with self.assertRaises(ValueError):
                queue.approve(r.id,f'Use Soulshot: {bad}.',parse,events,totals)
        self.assertIn(r.id,queue.pending)
        corrected=correction_message(r,'consumable',full='Use Soulshot: D-Grade.')
        queue.approve(r.id,corrected,parse,events,totals)
        self.assertEqual(events,[('t','consumable','You','Soulshot: D Grade',1,0,corrected)])
        self.assertEqual(totals,Counter())
        self.assertNotIn(r.id,queue.pending)
        with self.assertRaises(ValueError):
            queue.approve(r.id,corrected,parse,events,totals)

    def test_ocr_consensus_and_no_grade_guard(self):
        row=np.zeros((17,180,3),np.uint8);row[4:13,8:151]=(0,170,255)
        with patch('tracker.single_ocr',side_effect=['Use Soulshot: D-Grade.','Use Soulshot: D Grade.']):
            out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))
        self.assertEqual(len(out),1)
        self.assertEqual(out[0][0],'line')
        self.assertEqual(parse(out[0][1]),('consumable','You','Soulshot: D Grade',1,0))
        for grade in ('O-Grade','0-Grade'):
            self.assertIsNone(parse(f'Use Soulshot: {grade}.'))
        self.assertIsNone(recover_no_grade_soulshot(['Use Soulshot: Nio Grade,','Use Soulshot: Wo Grade,','Use Soulshot: D-Grade.']))

    def test_cost_keys_and_archived_events_share_one_name(self):
        self.assertEqual(key('Soulshot: D-Grade'),key('Soulshot: D Grade'))
        self.assertNotEqual(key('Soulshot: D-Grade'),key('Soulshot: C-Grade'))
        self.assertEqual(clean_prices({'Soulshot: D-Grade':'4'}),{'soulshot: d grade':'4'})
        report=cost_report([dict(consumable_prices={'Soulshot: D-Grade':'4'},events=[
            ('t','consumable','You','Soulshot: D Grade',1,0,''),
            ('t','consumable','You','Soulshot: D-Grade',1,0,'')])])
        self.assertEqual(len(report['rows']),1)
        self.assertEqual(report['rows'][0]['uses'],2)
        self.assertEqual(report['cost'],Decimal(8))
        self.assertEqual(report['unpriced'],0)
