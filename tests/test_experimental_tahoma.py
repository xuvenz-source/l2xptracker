import unittest
from unittest.mock import patch
import numpy as np
from experimental_tahoma import extend_lookup,sample,PROFILES,vital_candidate,compare_chat
from vital_digits import recognise_vital_pair
from test_vital_digits import sample as vital_sample

class ExperimentalTahomaTests(unittest.TestCase):
    def test_calibrated_profiles(self):
        self.assertEqual(PROFILES['Medium'],(32,13,3,'Box',(.5,0.),140))
        self.assertEqual(PROFILES['Fixed status'],(11,11,3,'Nearest',(0.,0.),80))
    def test_collision_does_not_replace_verified(self):
        self.assertEqual(extend_lookup({'a':'7'},{'1':'a','2':'b','3':'b','4':'c'}),{'a':'7','c':'4'})
    def test_verified_pair_survives_candidate_extension(self):
        expected,fraction,bar=vital_sample(2)
        with patch('experimental_tahoma.ENABLED',True),patch('experimental_tahoma.candidates',return_value={'0':'1/1'}):
            self.assertEqual(vital_candidate(bar,fraction),expected)
            self.assertIsNone(vital_candidate(bar,.1))
    def test_disabled_never_loads_font(self):
        with patch('experimental_tahoma.ENABLED',False),patch('experimental_tahoma.candidates',side_effect=AssertionError):
            self.assertIsNone(vital_candidate(np.zeros((12,100,3),np.uint8),.5))
    def test_comparison_does_not_emit_reward(self):
        with patch('experimental_tahoma.ENABLED',True),patch('experimental_tahoma.chat_candidate',return_value=(221,9)),patch('experimental_tahoma.count') as counter:
            self.assertIsNone(compare_chat(None,'xp',(221,9)))
            counter.assert_called_once_with('chat_new_agree')
    def test_texture_model_preserves_native_shape(self):
        a=np.zeros((10,10),np.uint8);a[2:8,3:7]=255
        b=sample(a,11,11,'Nearest',(0,0))
        self.assertEqual(np.count_nonzero(b),24)

    def test_abstention_skips_redundant_baseline_scan(self):
        with patch('experimental_tahoma.ENABLED',True),patch('experimental_tahoma.chat_candidate',return_value=None),patch('chat_native.recognise') as baseline,patch('experimental_tahoma.count') as counter:
            self.assertIsNone(compare_chat(None,'xp',(292,11)))
            baseline.assert_not_called()
            counter.assert_not_called()

    def test_vital_tables_are_bounded_exact_and_immutable(self):
        from experimental_tahoma import _vital_tables
        verified=((140,(('a','7'),)),(175,(('b','2'),)))
        generated=(('1','a'),('2','c'),('3','c'),('4','d'))
        _vital_tables.cache_clear()
        self.addCleanup(_vital_tables.cache_clear)
        first=_vital_tables(verified,generated)
        for _ in range(20):
            self.assertIs(_vital_tables(verified,generated),first)
        self.assertEqual(dict(first[140]),extend_lookup(dict(verified[0][1]),dict(generated)))
        self.assertEqual(dict(first[175]),extend_lookup(dict(verified[1][1]),dict(generated)))
        with self.assertRaises(TypeError):first[140]['a']='9'
        with self.assertRaises(TypeError):first[140]={}
        changed=((140,(('a','8'),)),verified[1])
        self.assertEqual(_vital_tables(changed,generated)[140]['a'],'8')
        self.assertEqual(_vital_tables(verified,(('5','e'),))[140]['e'],'5')
        for i in range(12):
            _vital_tables(verified,(('5',str(i)),))
        self.assertLessEqual(_vital_tables.cache_info().currsize,8)

    def test_vital_candidate_reuses_tables_but_reads_current_pixels_and_fraction(self):
        from experimental_tahoma import _vital_tables
        expected,fraction,bar=vital_sample(2)
        _vital_tables.cache_clear()
        self.addCleanup(_vital_tables.cache_clear)
        with patch('experimental_tahoma.ENABLED',True),patch('experimental_tahoma.safe_candidates',return_value={'0':'1/1'}),patch('vital_digits.recognise_vital_pair',wraps=recognise_vital_pair) as read:
            self.assertEqual(vital_candidate(bar,fraction),expected)
            self.assertIsNone(vital_candidate(bar,.1))
            self.assertIsNone(vital_candidate(np.zeros_like(bar),fraction))
            self.assertEqual(read.call_count,3)
            self.assertEqual(_vital_tables.cache_info().misses,1)
            self.assertEqual(_vital_tables.cache_info().hits,2)

    def test_counter_milestone_logging_does_not_hold_recognition_lock(self):
        from collections import Counter
        import experimental_tahoma as experiment
        snapshots=[]
        def log(message,snapshot):
            self.assertTrue(experiment._lock.acquire(blocking=False))
            try:snapshots.append(snapshot)
            finally:experiment._lock.release()
            # Simulate another recognition observation during slow log I/O.
            experiment.count('other')
        with patch.object(experiment,'_counts',Counter({'vitals_abstain':99})),patch.object(experiment,'diagnostic',side_effect=log) as logger:
            experiment.count('vitals_abstain')
            self.assertEqual(snapshots,[{'vitals_abstain':100}])
            self.assertEqual(experiment.counters(),{'vitals_abstain':100,'other':1})
            logger.assert_called_once()

    def test_report_reuses_only_static_corpus_and_detaches_nested_data(self):
        import experimental_tahoma as experiment
        from collections import Counter
        from unittest.mock import Mock
        experiment._static_corpus_report.cache_clear()
        self.addCleanup(experiment._static_corpus_report.cache_clear)
        with patch('chat_glyphs.inventory_summary',return_value={'profiles':{'xp':[1]}}) as inventory,patch(
                'chat_glyphs.normalized_ambiguity_summary',return_value={'pooled':{'9':2}}) as ambiguity,patch(
                'paired_glyphs.geometry_coverage_summary',return_value={'profiles':{'xp':3}}) as geometry,patch(
                'experimental_tahoma.candidates',return_value={}),patch('experimental_tahoma.known_shapes',return_value={}),patch(
                'experimental_tahoma._counts',Counter({'vitals_abstain':4})),patch('experimental_tahoma.ENABLED',True):
            first=experiment.report()
            first['shared_glyph_inventory']['profiles']['xp'].append(99)
            first['normalized_glyph_ambiguity']['pooled']['9']=99
            first['paired_glyph_geometry']['profiles']['xp']=99
            first['counts']['vitals_abstain']=99
            experiment.count('vitals_abstain')
            with patch('experimental_tahoma._active',False):
                second=experiment.report()
            self.assertEqual(second['shared_glyph_inventory'],{'profiles':{'xp':[1]}})
            self.assertEqual(second['normalized_glyph_ambiguity'],{'pooled':{'9':2}})
            self.assertEqual(second['paired_glyph_geometry'],{'profiles':{'xp':3}})
            self.assertEqual(second['counts'],{'vitals_abstain':5})
            self.assertFalse(second['active'])
            inventory.assert_called_once()
            ambiguity.assert_called_once()
            geometry.assert_called_once()
