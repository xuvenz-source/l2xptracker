"""Coverage and held-out blockers: not automatic label training."""
import unittest
from unittest.mock import patch
import numpy as np
from native_item_coverage import inventory,spelling_possible,inspect_case,summarize
from test_reviewed_1053 import row
from test_reviewed_06354_foregrounds import cases
from test_compositional_item_engine import yellow_row


class NativeItemCoverageTests(unittest.TestCase):
    def test_inventory_separates_observations_shapes_and_labels(self):
        for p in ('item','adena'):
            for h in (9,12):
                result=inventory(p,h)
                self.assertGreater(result['observations'],0)
                self.assertLessEqual(result['distinct_pairs'],result['observations'])
                self.assertEqual(sum(result['pair_outcomes'].values()),result['distinct_pairs'])
                self.assertTrue(set(result['verified_single_labels'])<=set(result['single_labels']))
                self.assertTrue(result['missing_letters'])
        held=inventory('adena',12,'Bloody Axe Insignia')
        self.assertEqual(held['observations'],7)
        self.assertEqual(held['distinct_pairs'],7)
        self.assertEqual(set(held['single_labels']),set('CargoB.'))
        self.assertEqual(len(held['missing_letters']),46)

    def test_label_composition_accounts_for_joined_groups(self):
        self.assertTrue(spelling_possible('Axe.',{'Ax','e','.'}))
        self.assertFalse(spelling_possible('Axe.',{'A','e','.'}))
        self.assertFalse(spelling_possible('Axe.',{'Ax','e'}))
        self.assertTrue(spelling_possible('Vine.',{'V','i','n','e','.'}))

    def test_identity_and_word_denominators_include_unavailable(self):
        samples=[('a','item','Iron Ore',row(1)),('b','item','Varnish',row(3))]
        samples.extend((source+'/%d'%i,p,label,r) for source,i,p,label,r,_,_ in cases() if p=='item')
        samples.extend(('held/%d'%i,'adena','Bloody Axe Insignia',yellow_row(i)) for i in (7,8))
        samples.append(('clipped','item','Iron Ore',row(1)[5:]))
        report=summarize(samples)
        self.assertEqual(report['rows'],8)
        self.assertEqual(report['item_identities'],6)
        for mode in ('character_only','legacy_veto'):
            self.assertEqual(sum(report['row_outcomes'][mode].values()),8)
            self.assertEqual(sum(report['identity_outcomes'][mode].values()),6)
            self.assertEqual(sum(report['word_outcomes'][mode].values()),19)
            self.assertEqual(report['word_outcomes'][mode]['unavailable'],2)
            self.assertEqual(report['row_outcomes'][mode].get('wrong',0),0)
            self.assertEqual(report['word_outcomes'][mode].get('wrong',0),0)
        self.assertTrue(report['blockers']['missing_label_composition'])
        print('native held-item coverage',report)

    def test_reference_never_used_to_select_candidate(self):
        with patch('native_item_coverage.inspect',return_value=dict(candidate=None,reason='layout',words=[])) as read:
            report=inspect_case('x','item','Iron Ore',row(1)[5:])
            self.assertEqual(report['layout'],'edge_pixels')
            self.assertEqual(read.call_count,2)
            for call in read.call_args_list:
                self.assertEqual(len(call.args),3)
                self.assertEqual(call.args[1],'item')
                self.assertTrue(callable(call.args[2]))
            self.assertEqual([w['status'] for w in report['words']],['unavailable','unavailable'])
