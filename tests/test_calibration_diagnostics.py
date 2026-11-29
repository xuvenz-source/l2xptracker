import unittest
import numpy as np
from calibrate_tahoma import compare, foreground_iou, digit_separation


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

    def test_foreground_overlap_ignores_background(self):
        a = np.zeros((10, 10), dtype=bool)
        b = a.copy()
        a[0, 0] = True
        b[0, 1] = True
        self.assertEqual(foreground_iou(a, b), 0.0)
        self.assertEqual(foreground_iou(a, a), 1.0)
        b[0, 0] = True
        self.assertEqual(foreground_iou(a, b), 0.5)
        self.assertEqual(compare({'1': b}, {'1': (a,)})['mean_foreground_iou'], 0.5)

    def test_digit_collision_is_not_unique_exact(self):
        a = np.array([[1, 1]], dtype=bool)
        result = compare({'3': a, '8': a.copy()}, {'3': (a,), '8': (a,)})
        self.assertEqual(result['exact'], 2)
        self.assertEqual(result['unique_exact'], 0)
        self.assertEqual(result['digit_collision_characters'], '38')

    def test_digit_separation_includes_unverified_digits(self):
        a = np.array([[1, 1], [1, 1]], dtype=bool)
        b = np.array([[1, 1], [0, 1]], dtype=bool)
        c = np.array([[1]], dtype=bool)
        self.assertEqual(digit_separation({'0': a, '3': b, '8': a.copy(), '9': c}), [
            {'pair': '03', 'different_pixels': 1},
            {'pair': '08', 'different_pixels': 0},
            {'pair': '38', 'different_pixels': 1},
        ])

    def test_digit_separation_empty(self):
        self.assertEqual(digit_separation({}), [])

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
