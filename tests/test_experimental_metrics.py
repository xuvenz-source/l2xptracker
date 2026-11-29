import unittest
from experimental_metrics import comparison, ShadowMetrics
from concurrent.futures import ThreadPoolExecutor


class ComparisonTests(unittest.TestCase):
    def test_outcomes(self):
        xp = ('xp','You','XP / SP',100,5)
        adena = ('adena','You','Adena',100,0)
        party = ('adena','Friend','Adena',100,0)
        cases = [
            ('xp',(100,5),xp,'agreement'),
            ('xp',(100,6),xp,'value_conflict'),
            ('xp',None,xp,'baseline_only'),
            ('xp',(100,5),None,'experimental_only'),
            ('xp',None,None,'both_unresolved'),
            ('xp',(100,5),adena,'category_conflict'),
            ('xp',None,adena,'other_message'),
            ('adena',(100,),adena,'agreement'),
            ('adena',(100,),party,'category_conflict'),
        ]
        for kind,candidate,event,expected in cases:
            with self.subTest(kind=kind,expected=expected):
                self.assertEqual(comparison(kind,candidate,event),expected)


class AggregateTests(unittest.TestCase):
    def test_empty(self):
        data = ShadowMetrics().snapshot()
        self.assertEqual(data['total'],0)
        self.assertIsNone(data['agreement'])
        self.assertIsNone(data['mean_ms'])

    def test_denominator_and_timing(self):
        metrics = ShadowMetrics()
        for outcome in ('agreement','agreement','value_conflict','experimental_only'):
            metrics.record(outcome,2)
        data = metrics.snapshot()
        self.assertEqual(data['total'],4)
        self.assertAlmostEqual(data['agreement'],2/3)
        self.assertEqual(data['mean_ms'],2)

    def test_concurrent_updates(self):
        metrics = ShadowMetrics()
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: metrics.record('agreement',1),range(1000)))
        self.assertEqual(metrics.snapshot()['total'],1000)
        self.assertEqual(metrics.snapshot()['mean_ms'],1)


if __name__ == '__main__':
    unittest.main()
