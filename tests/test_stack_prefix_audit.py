import unittest
from shared_item import shadow_prefix_number_outcome
from item_quantity import claim


class StackPrefixAuditTests(unittest.TestCase):
    def test_observed_35_and_98_arrow_conflicts_remain_conflicts(self):
        for quantity,reads in (
            (35,['You haye obtained 35 Vionoden Arrioyy,','You heave obtained 35 Wooden Arrow,','You hase obtained 25 Viooden Arroyy,']),
            (98,['You haye obtained 88 Yiionden Arrioyy,','You heave obtained 98 Wooden Arrow,','You hase obtained 98 Yooden Arrays,']),
        ):
            line=f'You have obtained {quantity} Wooden Arrow.'
            self.assertEqual(shadow_prefix_number_outcome((line,claim(line)),reads),'conflict')

    def test_observed_118_arrow_name_damage_does_not_become_quantity_conflict(self):
        line='You have obtained 118 Wooden Arrow.'
        reads=['You haye obtained 118 Viooden Arroyy,','You heave obtained 118 Wooden Arrow,','You have obtained 118 Viooden Arnos,']
        before=list(reads)
        self.assertEqual(shadow_prefix_number_outcome((line,claim(line)),reads),'agree')
        self.assertEqual(reads,before)

    def test_unknown_prefix_and_blank_claims_do_not_prove_agreement(self):
        line='You have obtained 118 Wooden Arrow.'
        candidate=(line,claim(line))
        for text in ('','You hove obtained 118 Wooden Arrow.','You heave obtained 118 Adena.'):
            self.assertNotEqual(shadow_prefix_number_outcome(candidate,[line,line,text]),'agree')
        self.assertEqual(shadow_prefix_number_outcome(None,[line]*3),'unavailable')
