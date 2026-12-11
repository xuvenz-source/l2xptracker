import unittest
from unittest.mock import patch
import numpy as np
from adena_full_message_06364_replay import inspect
from bundle_06348_1457_chat import cases as early_cases
from bundle_06348_1609_chat import cases as later_cases
from bone_arrow_06364_replay import cases as arrow_cases

class AdenaFullMessageTests(unittest.TestCase):
    def test_historical_full_cash_rows_never_produce_wrong_candidate(self):
        count=0
        for source,kind,line,row in (*early_cases(),*(c[:4] for c in later_cases())):
            if kind!='adena':continue
            count+=1
            expected=int(line.split()[3])
            result=inspect(row)
            if result['reason']=='inspected':
                for mode,(value,why) in result['full'].items():
                    self.assertIn(value,(None,expected),(source,mode,why))
                    if value is not None:self.assertTrue(result['context_verified'])
            print('06364 full cash comparison',source,expected,
                  {k:v for k,v in result.items() if k!='numeric_audit'})
        self.assertEqual(count,18)

    def test_other_items_and_clipped_cash_abstain(self):
        for _,_,row in arrow_cases():
            self.assertNotEqual(inspect(row)['reason'],'inspected')
        _,_,_,row=next(c for c in early_cases() if c[1]=='adena')
        row[0,10:20]=(255,255,0)
        self.assertEqual(inspect(row)['reason'],'edge_pixels')
        self.assertEqual(inspect(None)['reason'],'geometry')

    def test_full_candidate_requires_context_and_no_numeric_conflict(self):
        row=np.zeros((18,60,3),np.uint8)
        low=np.ones((9,30),bool)
        geometry=(low,low,[(0,2),(6,8),(12,14),(18,20),(24,26)])
        for context,original,expected in (
                (['You','have','obtained','Adena.'],'18',(18,'candidate')),
                (['You','have','obtained','Adena.'],'16',(None,'original_numeric_conflict')),
                (['You','have',None,'Adena.'],'18',(None,'context_unverified'))):
            with patch('adena_full_message_06364_replay._reward_geometry',return_value=(geometry,'layout_verified')),patch(
                    'adena_full_message_06364_replay.paired_word_details',
                    side_effect=[(x,'verified') for x in (*context,original)]),patch(
                    'adena_full_message_06364_replay.decode',return_value=(18,'verified')),patch(
                    'adena_full_message_06364_replay.candidate',return_value=(18,'verified')),patch(
                    'adena_full_message_06364_replay.compare',return_value={}):
                result=inspect(row)
            self.assertEqual(set(result['full'].values()),{expected})

if __name__=='__main__':unittest.main()
