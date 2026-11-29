import unittest
from experimental_metrics import comparison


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


if __name__ == '__main__':
    unittest.main()
