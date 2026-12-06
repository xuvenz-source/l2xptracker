import unittest
from joined_glyph_1106_replay import observations,overlay,run


class JoinedGlyph1106Tests(unittest.TestCase):
    def test_recurring_fragment_sources_and_exact_bits(self):
        records=list(observations())
        self.assertTrue(all(label in ('W','ow') and h==9 for _,_,label,h,_,_ in records))
        observed={(s,t,label,w,bits.hex()) for s,t,label,h,w,bits in records}
        # Directly extracted from the original archive, not from the audit.
        for source in (3,11):
            self.assertIn((source,195,'W',10,'84111485294a08a308c63180'),observed)
            self.assertIn((source,180,'ow',15,'00000001c88e49285550aaa15564447888'),observed)
        for source in (5,12):
            self.assertIn((source,195,'ow',15,'00000001c88e49285550aaa14564447088'),observed)

    def test_overlay_rejects_duplicate_source_and_conflicting_labels(self):
        bits=b'abc';shape=(180,9,2,bits)
        # Exercise the grouping logic; only original real masks enter run().
        first=(1,180,'ow',9,2,bits)
        second=(2,180,'ow',9,2,bits)
        for records,existing in (([first,first],{}),
                                 ([first,second],{2:{bits:{'W'}}}),
                                 ([first,second,(3,180,'W',9,2,bits)],{})):
            indexes,report=overlay(records,lambda *args:existing)
            self.assertEqual(indexes,{})
            self.assertFalse(report[0]['eligible'])
        original={}
        indexes,report=overlay([first,second],lambda *args:original)
        self.assertEqual(indexes[('adena',180,9)],{2:{bits:{'ow'}}})
        self.assertEqual(original,{})
        self.assertTrue(report[0]['eligible'])

    def test_full_replay_keeps_cash_and_conflicting_quantities_unaccepted(self):
        result=run()
        self.assertGreaterEqual(sum(v['eligible'] for v in result['variants']),3)
        for mode in ('baseline','expanded'):
            data=result[mode]
            self.assertEqual(len(data['rows']),23)
            self.assertEqual(data['controls'],69)
            self.assertEqual(data['false_controls'],[])
            for r in data['rows']:
                self.assertIn(r['candidate'],(None,r['expected']),r)
                if r['source']!='0913/2':self.assertIsNone(r['recovered'],r)
            self.assertEqual(data['recoveries'],1)
        self.assertGreaterEqual(result['expanded']['complete'],result['baseline']['complete'])
        print('JOINED GLYPH VARIANTS:',result['variants'])
        print('JOINED GLYPH REPLAY:',[(m,result[m]['complete'],result[m]['recoveries'],
              [(r['source'],r['reason']) for r in result[m]['rows']]) for m in ('baseline','expanded')])
