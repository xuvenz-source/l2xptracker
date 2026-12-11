import unittest
from unittest.mock import patch
from native_candidate_selftest import verify

class NativeCandidateSelfTest(unittest.TestCase):
    def test_exact_training_probes_and_negative_controls(self):
        self.assertIs(verify(),True)

    def test_wrong_staged_numeric_result_fails_closed(self):
        with patch('adena_digits_1053.decode',return_value=(385,'verified')):
            with self.assertRaisesRegex(RuntimeError,'Adena digit probe'):
                verify()

    def test_missing_observed_cash_witness_fails_closed(self):
        with patch('observed_adena_live.indexes',return_value=({}, {}, {})):
            with self.assertRaisesRegex(RuntimeError,'observed Adena pair probe'):
                verify()

    def test_missing_historical_library_fails_closed(self):
        with patch('historical_item_composition.indexes',return_value=({}, {}, {})):
            with self.assertRaisesRegex(RuntimeError,'historical composition index'):
                verify()
