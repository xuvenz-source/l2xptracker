import unittest
from paired_stack_expansion_replay import run_expansion


class PairedStackExpansionTests(unittest.TestCase):
    def test_full_row_historical_expansion_and_structural_controls(self):
        result=run_expansion()
        self.assertEqual(result['cases'],15)
        baseline=result['baseline'];expanded=result['expanded']
        for mode in (baseline,expanded):
            self.assertEqual(len(mode['details']),15)
            self.assertGreaterEqual(mode['controls'],30)
            self.assertEqual(mode['false_accepts'],[])
            for row in mode['details']:
                self.assertIn(row['candidate'],(None,row['expected']))
                if row['source'] in ('0913/1','0913/3','1005/9','1005/19'):
                    self.assertNotEqual(row['gate'],'agree')
                if row['gate']=='agree':
                    self.assertEqual(row['candidate'],row['expected'])
        self.assertEqual(baseline['controls'],expanded['controls'])
        self.assertEqual([r['source'] for r in baseline['details']],[r['source'] for r in expanded['details']])
        print('FULL YELLOW EXPANSION:',{name:{k:v for k,v in result[name].items() if k!='details'} for name in ('baseline','expanded')})
        print('FULL YELLOW GAPS:',[(r['source'],r['reason'],[(a['position'],a['expected'],a['gap']) for a in r['audit']]) for r in expanded['details']])
