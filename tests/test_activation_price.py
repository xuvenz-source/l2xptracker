import unittest
from decimal import Decimal
from consumable_costs import activation_price,clean_prices,cost_report,price


class ActivationPriceTests(unittest.TestCase):
    def test_explicit_unit_multipliers(self):
        for expr,expected in [('8 x 2','16'),('8 X 2','16'),('8 × 2','16'),('8*2','16'),
                              ('2.75 x 3','8.25'),('0.0001 x 2','0.0002'),('8 x 1','8'),
                              ('0 x 2','0'),('16','16')]:
            with self.subTest(expr=expr):
                self.assertEqual(activation_price(expr),expected)

    def test_invalid_or_overflowing_expressions_rejected(self):
        for expr in ('8 x 0','8 x -2','8 x 2.5','8 x 10000','8 x 2 x 2',
                     '1e3 x 2','999999999999 x 2','8/2','-8 x 2','8 x',''):
            with self.subTest(expr=expr):
                with self.assertRaises(ValueError):activation_price(expr)

    def test_storage_and_existing_session_accounting_unchanged(self):
        name='Soulshot: D Grade'
        rows=[('t','consumable','You',name,1,0,'')]*100
        before=dict(events=rows,consumable_prices={name:'8'})
        after=dict(events=rows,consumable_prices={name:activation_price('8 x 2')})
        self.assertEqual(cost_report([before])['cost'],Decimal(800))
        self.assertEqual(cost_report([after])['cost'],Decimal(1600))
        merged=cost_report([before,after])
        self.assertEqual(merged['cost'],Decimal(2400))
        self.assertEqual(merged['rows'][0]['uses'],200)
        self.assertEqual(merged['rows'][0]['prices'],{Decimal(8),Decimal(16)})
        self.assertEqual(clean_prices({name:'8 x 2'}),{})
        with self.assertRaises(ValueError):price('8 x 2')


if __name__=='__main__':unittest.main()
