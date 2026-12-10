"""Native composition is a measured, non-authorizing diagnostic shadow."""
import unittest
from unittest.mock import patch,Mock
from performance_stats import PerformanceStats
import experimental_tahoma as e
from native_item_shadow import compare,counters
from test_reviewed_1053 import row
from test_compositional_item_engine import yellow_row
from shared_item import _item_layout_details


class NativeCompositionShadowTests(unittest.TestCase):
    def test_shared_layout_and_retained_complete_rows(self):
        for rgb,p,expected in ((row(1),'item',('You','Iron Ore',1)),
                (row(3),'item',('You','Varnish',1)),
                (yellow_row(2),'adena',('You','Bloody Axe Insignia',1)),
                (yellow_row(7),'adena',('You','Bloody Axe Insignia',1))):
            layout,_=_item_layout_details(rgb,p)
            provider=Mock(return_value=layout)
            result=compare(rgb,p,_layout_for=provider)
            provider.assert_called_once_with()
            for mode,(value,reason) in result.items():
                self.assertIn(value,(None,expected),(p,mode,value,reason))
            self.assertEqual(compare(rgb,p),result)
            print('native composition shadow retained',p,expected,result)

    def test_rejected_layout_does_not_load_indexes_or_read(self):
        with patch('native_item_shadow.indexes') as idx,patch(
                'native_item_shadow.personal_item_context_details') as baseline:
            result=compare(row(1),'item',_layout_for=lambda:None)
            self.assertEqual(result,dict(baseline=(None,'layout'),composition=(None,'layout')))
            idx.assert_not_called();baseline.assert_not_called()

    def test_aggregate_outcomes_and_no_private_text_or_candidate_return(self):
        stats=PerformanceStats();candidate=('You','Private Item',1)
        for accepted,want in ((None,'unconfirmed'),(candidate,'agree'),(('You','Other Item',1),'disagree')):
            with patch.object(e,'active',return_value=True),patch.object(e,'count_many') as count,patch(
                    'performance_stats.performance',stats),patch('native_item_shadow.compare',
                    return_value=dict(baseline=(None,'private reason'),composition=(candidate,'candidate'))) as reader:
                provider=lambda:None
                self.assertIsNone(e.compare_native_item_composition(row(1),'item',accepted,_layout_for=provider))
                reader.assert_called_once()
                self.assertEqual(len(reader.call_args.args),2)
                self.assertIs(reader.call_args.kwargs['_layout_for'],provider)
                count.assert_called_once()
                labels=list(count.call_args.args[0])
                self.assertIn('native_composition_item_composition_'+want,labels)
                self.assertIn('native_composition_item_baseline_reason_unknown',labels)
                self.assertIn('native_composition_item_transition_composition_only',labels)
                self.assertNotIn('Private',str(labels));self.assertNotIn('private reason',str(labels))
        self.assertEqual(stats.operation('recognition_native_composition_shadow')['calls'],3)
        with patch.object(e,'active',return_value=False),patch('native_item_shadow.compare') as reader:
            e.compare_native_item_composition(row(1),'item',None)
            reader.assert_not_called()

    def test_shadow_error_is_contained(self):
        with patch.object(e,'active',return_value=True),patch.object(e,'count') as count,patch(
                'native_item_shadow.compare',side_effect=RuntimeError('private pixels')):
            self.assertIsNone(e.compare_native_item_composition(row(1),'item',None))
            count.assert_called_once_with('native_composition_item_error')

    def test_tracker_keeps_credited_output_and_ocr_calls(self):
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        from test_reviewed_yellow_shadow import cases
        _,event,rgb,_,_=next(c for c in cases() if c[0]==12)
        text='You have obtained '+event[2]+'.'
        results=[]
        for evidence in (None,Mock()):
            with patch('tracker.tahoma_active',return_value=True),patch.object(e,'active',return_value=True),patch(
                    'tracker.single_ocr',return_value=text) as ocr,patch.object(e,'count'),patch.object(e,'count_many'),patch.object(
                    e,'compare_native_item_composition',wraps=e.compare_native_item_composition) as shadow:
                results.append((list(configured_ocr_rows([rgb],CUSTOM_COLOURS,use_templates=True,evidence=evidence)),ocr.call_count))
                if evidence is None:shadow.assert_not_called()
                else:
                    shadow.assert_called_once()
                    self.assertEqual(shadow.call_args.args[1],'adena')
                    self.assertTrue(callable(shadow.call_args.kwargs['_layout_for']))
        self.assertEqual(results[0],results[1])
