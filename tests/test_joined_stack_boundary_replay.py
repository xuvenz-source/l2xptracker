import unittest
from unittest.mock import patch
from joined_stack_boundary_replay import run,research_reader
from shared_item import paired_personal_stack_details
from yellow_stack_06346_1106_data import cases


class JoinedStackBoundaryTests(unittest.TestCase):
    def test_adaptive_full_row_is_comparison_only_and_preserves_vetoes(self):
        report=run()
        for mode in ('strict','adaptive'):
            result=report[mode]
            self.assertEqual(len(result['rows']),23)
            self.assertEqual(result['controls'],115)
            self.assertEqual(result['false_controls'],[])
            for row in result['rows']:
                self.assertIn(row['candidate'],(None,row['expected']),row)
                self.assertLessEqual(len(row['shifts']),1)
                if row['source']!='0913/2':self.assertNotEqual(row['gate'],'agree',row)
            self.assertEqual(result['gates'].get('agree'),1)
        self.assertGreaterEqual(report['adaptive']['complete'],report['strict']['complete'])
        print('ADAPTIVE STACK COMPARISON:',[(mode,report[mode]['complete'],
              report[mode]['gates'],report[mode]['rows']) for mode in ('strict','adaptive')])

    def test_custom_name_reader_cannot_repair_missing_number(self):
        # 11:06 row 02 has an unresolved number at the low threshold.
        row=next(row for source,_,row,_,_ in cases() if source==2)
        with patch('paired_glyphs.paired_word_details',side_effect=[
                ('You','verified'),('have','verified'),('obtained','verified'),
                (None,'no_common_segmentation')]):
            def forbidden(*args):raise AssertionError('name reader reached before verified amount')
            self.assertEqual(paired_personal_stack_details(row,'adena',_name_reader=forbidden),
                             (None,'number_no_common_segmentation'))

    def test_adaptive_reader_never_overrides_ambiguous_strict_word(self):
        reader,shifts=research_reader(lambda *args:{})
        with patch('paired_glyphs.paired_word_details',return_value=(None,'ambiguous_segmentation')):
            with patch('joined_stack_boundary_replay.compare_paths',side_effect=AssertionError('ambiguity must veto')):
                self.assertEqual(reader(None,None,'adena'),(None,'ambiguous_segmentation'))
        self.assertEqual(shifts,[])

    def test_adaptive_reader_limits_contraction_to_one_alphabetic_group_word(self):
        reader,shifts=research_reader(lambda *args:{})
        with patch('paired_glyphs.paired_word_details',return_value=(None,'no_common_segmentation')):
            with patch('joined_stack_boundary_replay.compare_paths',return_value=('Arrow.','one_column_shift')):
                self.assertEqual(reader(None,None,'adena'),('Arrow.','one_column_shift'))
                self.assertEqual(reader(None,None,'adena'),(None,'multiple_name_shifts'))
        self.assertEqual(shifts,['Arrow.'])
        reader,shifts=research_reader(lambda *args:{})
        with patch('paired_glyphs.paired_word_details',return_value=(None,'no_common_segmentation')):
            with patch('joined_stack_boundary_replay.compare_paths',return_value=('123','one_column_shift')):
                self.assertEqual(reader(None,None,'adena'),(None,'nonalphabetic_shift'))
        self.assertEqual(shifts,[])
