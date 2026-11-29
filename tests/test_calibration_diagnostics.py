import unittest
import numpy as np
from calibrate_tahoma import compare


class CalibrationDiagnosticsTests(unittest.TestCase):
    def test_missing_dimensions_and_collisions(self):
        a = np.array([[1, 0], [1, 1]], dtype=bool)
        b = np.array([[1]], dtype=bool)
        result = compare(
            {'1': a, 'I': a.copy(), '2': b},
            {'1': (a,), '2': (a,), '3': (a,)},
        )
        self.assertEqual(result['known'], 3)
        self.assertEqual(result['exact'], 1)
        self.assertEqual(result['same_dimensions'], 1)
        self.assertEqual(result['exact_characters'], '1')
        self.assertEqual(result['missing_characters'], '3')
        self.assertEqual(result['dimension_mismatch_characters'], '2')
        self.assertEqual(result['ambiguous_characters'], '1')
        self.assertAlmostEqual(result['mean_agreement'], 0.3333)

    def test_empty_reference(self):
        result = compare({}, {})
        self.assertEqual(result['mean_agreement'], 0.0)
        self.assertEqual(result['ambiguous_characters'], '')

    def test_alternative_verified_mask(self):
        a = np.array([[1, 0]], dtype=bool)
        b = np.array([[1, 1]], dtype=bool)
        result = compare({'7': b}, {'7': (a, b)})
        self.assertEqual(result['exact_characters'], '7')
        self.assertEqual(result['ambiguous_characters'], '')


if __name__ == '__main__':
    unittest.main()
