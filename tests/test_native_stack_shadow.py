"""Independent green stack shadow: quantity can succeed when name abstains."""
import unittest
from unittest.mock import Mock,patch
from native_stack_shadow import compare,counters,eligible,baseline_quantity
from native_stack_composition import inspect_stack
from test_native_stack_composition import composed_stack
from test_item_words import rows,CHAIN
from shared_item import _item_layout_details
from performance_stats import PerformanceStats
import experimental_tahoma as e


class NativeStackShadowTests(unittest.TestCase):
    def test_both_modes_share_prepared_layout_without_expected_text(self):
        row=composed_stack()
        layout,_=_item_layout_details(row,'item')
        provider=Mock(return_value=layout)
        prefix=[('You','strict'),('have','strict'),('obtained','strict')]
        with patch('native_stack_composition.contextual_details',side_effect=prefix*2),patch(
                'native_stack_shadow.paired_word_details',side_effect=[('23','verified'),(None,'no_common_segmentation')]),patch(
                'native_stack_composition.quantity_details',return_value=(23,'verified')),patch(
                'native_stack_composition.decode_name',return_value=('Vine.','verified')):
            results=compare(row,_layout_for=provider)
        provider.assert_called_once_with()
        self.assertEqual(results['baseline'],dict(candidate=None,quantity=23,reason='name_no_common_segmentation'))
        self.assertEqual(results['composition'],dict(candidate=('You','Vine',23),quantity=23,reason='candidate'))
        labels=counters(results,('You','Vine',23))
        self.assertIn('native_stack_composition_full_transition_composition_only',labels)
        self.assertIn('native_stack_composition_quantity_transition_both_agree',labels)

    def test_number_failure_never_defaults_or_reads_name(self):
        row=composed_stack()
        with patch('native_stack_composition.contextual_details',side_effect=[
                ('You','strict'),('have','strict'),('obtained','strict')]),patch(
                'native_stack_composition.quantity_details',return_value=(None,'no_common_segmentation')),patch(
                'native_stack_composition.decode_name') as name:
            result=inspect_stack(row,Mock())
        self.assertIsNone(result['quantity']);self.assertIsNone(result['candidate'])
        name.assert_not_called()
        lo,hi,_=_item_layout_details(row,'item')[0]
        for text in ('0','02','O','2,3','-1'):
            with patch('native_stack_shadow.paired_word_details',return_value=(text,'verified')):
                self.assertEqual(baseline_quantity(lo[:,:5],hi[:,:5]),(None,'quantity_grammar'))

    def test_scheduling_is_role_scoped_and_does_not_use_rejected_event(self):
        accepted=('item','You','Iron Ore',23,0)
        self.assertTrue(eligible('line',accepted,[],None))
        self.assertFalse(eligible('line',('item','Other','Iron Ore',23,0),[],None))
        self.assertFalse(eligible('line',('item','You','Iron Ore',1,0),[],None))
        self.assertFalse(eligible('uncertain:item',accepted,[],None))
        self.assertTrue(eligible('uncertain:item',None,['You have obtained 23 Iron Ore.'],None))
        self.assertTrue(eligible('uncertain:item',None,[],('You have obtained 23 Iron Ore.',('explicit',('You','Iron Ore',23)))))
        self.assertFalse(eligible('uncertain:adena',accepted,['You have obtained 23 Iron Ore.'],None))

    def test_bounded_counters_timing_and_no_return_value(self):
        stats=PerformanceStats()
        results=dict(baseline=dict(candidate=None,quantity=23,reason='Private reason'),
                     composition=dict(candidate=('You','Private Item',23),quantity=23,reason='candidate'))
        with patch.object(e,'active',return_value=True),patch.object(e,'count_many') as count,patch(
                'performance_stats.performance',stats),patch('native_stack_shadow.compare',return_value=results) as reader:
            self.assertIsNone(e.compare_native_stack_composition(None,None))
            reader.assert_called_once_with(None,_layout_for=None)
            count.assert_called_once()
            labels=list(count.call_args.args[0])
            self.assertIn('native_stack_composition_baseline_quantity_unconfirmed',labels)
            self.assertIn('native_stack_composition_baseline_reason_unknown',labels)
            self.assertNotIn('Private',str(labels));self.assertNotIn('23',str(labels))
        self.assertEqual(stats.operation('recognition_native_stack_shadow')['calls'],1)
        with patch.object(e,'active',return_value=False),patch('native_stack_shadow.compare') as reader:
            e.compare_native_stack_composition(None,None);reader.assert_not_called()
        with patch.object(e,'active',return_value=True),patch.object(e,'count') as count,patch(
                'native_stack_shadow.compare',side_effect=RuntimeError('private')):
            self.assertIsNone(e.compare_native_stack_composition(None,None))
            count.assert_called_once_with('native_stack_composition_error')

    def test_tracker_withheld_stack_shadow_preserves_three_read_gate(self):
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        _,row=next(rows())
        text='You have obtained 2 '+CHAIN+'.'
        outputs=[]
        for evidence in (None,Mock()):
            with patch('tracker.tahoma_active',return_value=True),patch.object(e,'active',return_value=True),patch.object(
                    e,'count'),patch.object(e,'count_many'),patch('tracker.single_ocr',return_value=text) as ocr,patch.object(
                    e,'compare_native_stack_composition',wraps=e.compare_native_stack_composition) as shadow:
                result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True,evidence=evidence))
                outputs.append((result,ocr.call_count))
                if evidence is None:shadow.assert_not_called()
                else:
                    shadow.assert_called_once()
                    self.assertIsNone(shadow.call_args.args[1])
        self.assertEqual(outputs[0],outputs[1])
        self.assertEqual(outputs[0][1],3)
        self.assertEqual(outputs[0][0][0][0],'uncertain:item')
