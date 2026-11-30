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

