from decimal import Decimal
import unittest
from history import rate
from appearance import trend_values

class DecimalRateTests(unittest.TestCase):
    def test_decimal_money_with_float_duration(self):
        self.assertEqual(rate(Decimal('12.50'), 30.0), '1,500')
        self.assertEqual(rate(Decimal('-12.50'), 30.0), '-1,500')
        self.assertEqual(rate(Decimal('0'), 1.0), '0')
        self.assertEqual(rate(Decimal('12.50'), 0.0), '—')
        self.assertEqual(rate(100, 30.0), '12,000')

    def test_chart_values_are_float_compatible(self):
        values=trend_values(30.0,100,Decimal('12.50'),2)
        self.assertEqual(values,(12000.0,1500.0,240.0))
        self.assertTrue(all(isinstance(n,float) for n in values))
