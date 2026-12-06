import unittest
from unittest.mock import patch
import numpy as np
from shared_item import paired_personal_stack_details,shadow_stack_corroboration
from yellow_stack_06346_data import cases
from yellow_stack_06346_replay import run_replay


class PairedPersonalStackTests(unittest.TestCase):
    def read(self,words):
        low=np.ones((9,len(words)),bool)
        spans=[(i,i+1) for i in range(len(words))]
        replies=[(w,'candidate') if w is not None else (None,'no_common_segmentation') for w in words]
        with patch('shared_item._aligned_item_layout',return_value=(low,low,spans)),patch('paired_glyphs.paired_word_details',side_effect=replies):
            return paired_personal_stack_details(None,'adena')

    def test_complete_personal_stack_only(self):
        self.assertEqual(self.read(['You','have','obtained','2','Varnish.']),
                         (('You have obtained 2 Varnish.',('explicit',('You','Varnish',2))),'candidate'))
        for words in (
            ['Alice','has','obtained','2','Varnish.'],
            ['You','have','earned','1','Varnish.'],
            ['You','have','earned','02','Varnish.'],
            ['You','have','earned','2','Adena.'],
            ['You','have','earned','2','Varnish'],
            ['You','have','earned','2','Varnish','2.'],
            ['You','have','earned','2',None],
            ['You','have','earned','2'],
        ):
            with self.subTest(words=words):self.assertIsNone(self.read(words)[0])

    def test_all_recorded_candidates_and_conflicts(self):
        report=run_replay()
        self.assertEqual(report['cases'],15)
        for row in report['details']:
            if row['paired'] is not None:self.assertEqual(row['paired'],row['expected'])
            if row['paired_gate']=='agree':
                self.assertEqual(row['paired'],row['expected'])
                self.assertEqual(row['reference_text_gate'],'agree')
            if row['source'] in ('0913/1','0913/3','1005/9','1005/19'):
                self.assertNotEqual(row['paired_gate'],'agree')
            if row['strict'] is not None:self.assertEqual(row['paired'],row['candidate'])
        print('PAIRED STACK REPLAY:',[(r['source'],r['paired_reason'],r['paired_gate'],r['strict_reason']) for r in report['details']])

    def test_bad_geometry_and_wrong_profile_never_decode(self):
        for source,_,row,_ in cases():
            with self.subTest(source=source):
                blank=np.zeros_like(row)
                clipped=row.copy();clipped[0,0]=(255,255,0)
                wrong=row.copy();wrong[:,:,1]=0
                for invalid in (blank,clipped,wrong):
                    self.assertIsNone(paired_personal_stack_details(invalid,'adena')[0])
                self.assertIsNone(paired_personal_stack_details(row,'item')[0])
