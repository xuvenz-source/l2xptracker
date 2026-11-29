import unittest
from unittest.mock import Mock,patch
from tracker import recover_adena_digits


class LiveAdenaDamageTests(unittest.TestCase):
    def test_reported_g2_requires_verified_pixels_and_numeric_reads(self):
        reads=['You have earned G2 Adena.','You have earned 62 Adena,','You have xarmed G2 Adena.']
        reader=Mock(return_value='62')
        crop=object()
        with patch('tracker.strict_adena',return_value=(62,crop)):
            self.assertEqual(recover_adena_digits(None,reads,reader),62)
        self.assertEqual(reader.call_count,2)
        with patch('tracker.strict_adena',return_value=None):
            self.assertIsNone(recover_adena_digits(None,reads,reader))

    def test_dollar_damage_requires_both_numeric_reads(self):
        for token,amount in [('$4',54),('1$1',151)]:
            reads=[f'You have earned {token} Adena.']*3
            with patch('tracker.strict_adena',return_value=(amount,object())):
                self.assertEqual(recover_adena_digits(None,reads,Mock(return_value=str(amount))),amount)
                self.assertIsNone(recover_adena_digits(None,reads,Mock(side_effect=[str(amount),''])))
                self.assertIsNone(recover_adena_digits(None,reads,Mock(return_value='999')))

    def test_conflicting_valid_value_or_incompatible_alias_rejected(self):
        with patch('tracker.strict_adena',return_value=(62,object())):
            for other in ('You have earned 82 Adena.','You have earned G3 Adena.','You have obtained Iron Ore.'):
                self.assertIsNone(recover_adena_digits(None,['You have earned G2 Adena.',other],Mock(return_value='62')))

    def test_unobserved_damage_does_not_trigger_recovery(self):
        with patch('tracker.strict_adena',return_value=(62,object())):
            self.assertIsNone(recover_adena_digits(None,['You have earned B2 Adena.'],Mock(return_value='62')))
