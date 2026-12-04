"""Direct stack recognition is comparison-only, with a separate strict quantity."""
import unittest
from unittest.mock import patch
import numpy as np
from independent_stack_replay import candidate_details,stack_geometry,fixture_cases,run_stack_replay
from paired_glyphs import _paired_packed

class IndependentStackReplayTests(unittest.TestCase):
    def test_exact_name_and_quantity_without_ocr_candidate(self):
        source,p,row,expected,quantity=next(fixture_cases())
        geometry,_=stack_geometry(row,p)
        self.assertIsNotNone(geometry)
        with patch('independent_stack_replay.contextual_details',side_effect=[('You','strict'),('have','strict'),('obtained','strict'),('Animal','strict'),('Bone.','strict')]),patch('paired_glyphs.paired_word_details',return_value=('3','verified')) as read:
            self.assertEqual(candidate_details(row,p),(('You','Animal Bone',3),3,'candidate'))
            read.assert_called_once()
            self.assertEqual(read.call_args.args[2],p)

    def test_bad_numeric_token_never_uses_contextual_alternative(self):
        _,p,row,_,_=next(fixture_cases())
        for text,reason in (('03','verified'),('0','verified'),('O','verified'),(None,'ambiguous_segmentation')):
            with patch('independent_stack_replay.contextual_details',side_effect=[('You','strict'),('have','strict'),('obtained','strict')]) as context,patch('paired_glyphs.paired_word_details',return_value=(text,reason)):
                value,amount,why=candidate_details(row,p)
                self.assertIsNone(value);self.assertIsNone(amount)
                self.assertTrue(why.startswith('number_'))
                self.assertEqual(context.call_count,3)

    def test_incomplete_name_keeps_only_diagnostic_token(self):
        _,p,row,_,_=next(fixture_cases())
        for names,reason in (([(None,'independent_missing')],'name_independent_missing'),
                             ([('Adena','strict'),('Adena.','strict')],'currency'),
                             ([('Animal','strict'),('Bone','strict')],'terminal_punctuation')):
            with patch('independent_stack_replay.contextual_details',side_effect=[('You','strict'),('have','strict'),('obtained','strict'),*names]),patch('paired_glyphs.paired_word_details',return_value=('3','verified')):
                self.assertEqual(candidate_details(row,p),(None,3,reason))

    def test_geometry_and_party_prefix_rejection(self):
        _,p,row,_,_=next(fixture_cases())
        geometry,_=stack_geometry(row,p)
        start=geometry[2][0][0]
        with patch('independent_stack_replay.contextual_details') as context:
            self.assertEqual(candidate_details(row[:,start:],p),(None,None,'edge_pixels'))
            context.assert_not_called()
        with patch('independent_stack_replay.contextual_details',side_effect=[('Other','strict'),('has','strict'),('obtained','strict')]),patch('paired_glyphs.paired_word_details') as read:
            self.assertEqual(candidate_details(row,p),(None,None,'prefix_grammar'))
            read.assert_not_called()

    def test_historical_and_negative_replay_accounting(self):
        report=run_stack_replay()
        cases=list(fixture_cases())
        for mode in ('existing_pooled_gate','independent_base','independent_expanded'):
            result=report[mode]
            self.assertEqual(result['cases'],len(cases))
            self.assertEqual(sum(result['outcomes'].values()),len(cases))
            self.assertEqual(result['outcomes'].get('wrong',0),0)
            self.assertEqual(result['outcomes'].get('false_accept',0),0)
            self.assertEqual(sum(result['positive_amount_tokens'].values()),sum(r[3] is not None for r in cases))
            self.assertEqual(result['positive_amount_tokens'].get('wrong',0),0)
        for data in report['synthetic_controls'].values():
            self.assertGreater(data['cases'],0)
            self.assertEqual(data['outcomes'],{'correct_reject':data['cases']})
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(run_stack_replay(),report)
