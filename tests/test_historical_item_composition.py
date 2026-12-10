import unittest
from unittest.mock import patch
import numpy as np
from historical_item_composition import historical_groups,indexes,inventory,evaluate_words
from historical_glyph_batch2 import word_cases
from native_item_composition import name_indexes,decode_name
from glyph_core import unpack_mask


class HistoricalItemCompositionTests(unittest.TestCase):
    def test_checked_training_shapes_expand_without_mutating_identity_corpus(self):
        for p in ('item','adena'):
            before=name_indexes(p,9,None,False)
            rows,rejected=historical_groups(p)
            self.assertTrue(rows)
            for h in (9,12):
                r=inventory(p,h)
                self.assertGreater(r['historical_observations'],0)
                self.assertEqual(r['expanded_pairs']-r['baseline_pairs'],r['new_pairs'])
                self.assertGreaterEqual(r['expanded_pairs'],r['baseline_pairs'])
                print('historical composition inventory',p,h,r)
            self.assertIs(name_indexes(p,9,None,False),before)

    def test_source_exclusion_and_preserved_conflicts(self):
        r=('Z',9,1,'ff80','ff80')
        with patch('historical_item_composition.observations',return_value=()),patch(
                'historical_item_composition.historical_groups',return_value=((('a',r),('b',('I',*r[1:]))),())):
            indexes.cache_clear()
            self.addCleanup(indexes.cache_clear)
            m=np.ones((9,1),bool)
            self.assertIsNone(decode_name(m,m,'item',indexes('item',9,legacy_veto=False))[0])
            self.assertEqual(decode_name(m,m,'item',indexes('item',9,'b',legacy_veto=False)),('Z','verified'))
            self.assertEqual(decode_name(m,m,'item',indexes('item',9,'a',legacy_veto=False)),('I','verified'))
            self.assertIsNone(decode_name(m,m,'item',indexes('item',9,expanded=False,legacy_veto=False))[0])

    def test_historical_word_replay_scores_all_modes(self):
        result=evaluate_words(word_cases())
        self.assertGreater(result['cases'],0)
        for counts in result['outcomes'].values():
            self.assertEqual(sum(counts.values()),result['cases'])
        print('historical native composition replay',result)
