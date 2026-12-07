"""End-to-end recorded OCR replay parity, including uncached pixel paths.

Disabling reuse is not a historical version comparison. It uses the
same decoder and recorded votes but reconstructs every requested mask.
"""
from collections import Counter
from contextlib import ExitStack
import unittest
from unittest.mock import patch
import numpy as np
import chat_native
import chat_style
import tracker
from bundle_06348_1457_chat import cases as accepted_cases
from bundle_06348_1538_data import cases as disputed_cases
from bundle_06348_1609_chat import cases as final_cases


def records():
    for source,kind,line,row in accepted_cases():
        yield '1457',source,kind,row,()
    for cohort,fixture in (('1538',disputed_cases),('1609',final_cases)):
        for source,kind,line,row,reads in fixture():
            yield cohort,source,kind,row,reads


def replay(row,reads,uncached):
    calls=Counter()
    original=chat_native.colour_mask
    def direct_mask(pixels,kind,threshold):
        calls[kind,threshold]+=1
        return original(pixels,kind,threshold)
    def direct_green(pixels):
        def read(t):
            calls['item',t]+=1
            r,g,b=pixels.transpose(2,0,1)
            return (g>=t)&(r<90)&(b<90)
        return read
    green=chat_native.green_mask_reader
    def cached_green(pixels):
        source=green(pixels)
        if source is None:return None
        seen=set()
        def read(t):
            if t not in seen:calls['item',t]+=1;seen.add(t)
            return source(t)
        return read
    with ExitStack() as stack:
        stack.enter_context(patch('tracker.tahoma_active',return_value=True))
        stack.enter_context(patch('chat_native.colour_mask',side_effect=direct_mask))
        stack.enter_context(patch('tracker.green_mask_reader',side_effect=direct_green if uncached else cached_green))
        if uncached:
            stack.enter_context(patch('tracker.reward_mask_reader',side_effect=lambda row,kind:lambda t:direct_mask(row,kind,t)))
            stack.enter_context(patch('tracker.shot_mask_reader',side_effect=lambda row:lambda t:direct_mask(row,'shot',t)))
            stack.enter_context(patch('tracker.row_palette_reader',side_effect=lambda row,colours:lambda tolerance=40:chat_style.pixel_masks(row,colours,tolerance)))
        ocr=stack.enter_context(patch('tracker.single_ocr',side_effect=reads or AssertionError('native control invoked OCR')))
        outcome=list(tracker.configured_ocr_rows([row],chat_style.CUSTOM_COLOURS,use_templates=True))
        inputs=[(c.args[0].copy(),c.kwargs.get('nearest',False)) for c in ocr.call_args_list]
        return outcome,inputs,calls


class PipelineMaskParityTests(unittest.TestCase):
    def test_cached_pipeline_matches_uncached_recorded_replays(self):
        totals=Counter();seen=set()
        for cohort,source,kind,row,reads in records():
            with self.subTest(cohort=cohort,source=source):
                actual,actual_inputs,actual_counts=replay(row,reads,False)
                expected,expected_inputs,expected_counts=replay(row,reads,True)
                self.assertEqual(actual,expected)
                self.assertEqual(len(actual_inputs),len(expected_inputs))
                for (a,an),(b,bn) in zip(actual_inputs,expected_inputs):
                    self.assertEqual(an,bn)
                    np.testing.assert_array_equal(a,b)
                self.assertTrue(all(n<=1 for n in actual_counts.values()),actual_counts)
                self.assertLessEqual(sum(actual_counts.values()),sum(expected_counts.values()))
                totals['cached_masks']+=sum(actual_counts.values())
                totals['uncached_masks']+=sum(expected_counts.values())
                totals['ocr_calls']+=len(actual_inputs)
                seen.add((cohort,source))
        self.assertEqual(len(seen),49)
        self.assertLess(totals['cached_masks'],totals['uncached_masks'])
        print('RECORDED PIPELINE MASK PARITY:',dict(totals))

    def test_wrapped_sweeper_reuses_each_physical_row_without_skipping_votes(self):
        first=np.zeros((19,100,3),np.uint8)
        first[5:12,10:60]=(0,255,0)
        second=np.zeros_like(first);second[6:13,20:50]=(0,255,0)
        reads=['You have obtained Iron Ore by using']*3+['Sweeper.']*3
        with patch('chat_style._pixel_ownership',wraps=chat_style._pixel_ownership) as owners,patch('tracker.single_ocr',side_effect=reads) as ocr:
            outcome,line=tracker._wrapped_sweeper_rows(first,second,chat_style.CUSTOM_COLOURS,None)
            self.assertEqual(outcome,'line')
            self.assertEqual(tracker.parse(line),('item','You','Iron Ore',1,0))
            self.assertEqual(owners.call_count,2)
            self.assertEqual(ocr.call_count,6)
            for index,c in enumerate(ocr.call_args_list):
                row=first if index<3 else second
                tolerance=(40,55,30)[index%3]
                expected=chat_style.pixel_masks(row,chat_style.CUSTOM_COLOURS,tolerance)[('item',)]
                np.testing.assert_array_equal(c.args[0],tracker.ocr_mask_image(expected))

    def test_selected_palette_path_matches_full_group_materialization(self):
        # Compare only the new selected-palette path. Other recognition
        # and preprocessing caches are unchanged in both runs.
        original=chat_style.row_palette_reader
        totals=Counter()
        def run(row,reads,selected):
            materialized=0
            def make(pixels,colours):
                reader=original(pixels,colours)
                def full(tolerance=40):
                    nonlocal materialized
                    masks=reader(tolerance)
                    materialized+=len(masks)
                    return masks
                if selected:
                    def one(tolerance,group):
                        nonlocal materialized
                        mask=reader.selected(tolerance,group)
                        materialized+=mask is not None
                        return mask
                    full.selected=one
                    full.counts=reader.counts
                return full
            with patch('tracker.row_palette_reader',side_effect=make),patch(
                    'tracker.tahoma_active',return_value=True),patch(
                    'tracker.single_ocr',side_effect=reads or AssertionError('native OCR')) as ocr:
                result=list(tracker.configured_ocr_rows([row],chat_style.CUSTOM_COLOURS,use_templates=True))
            inputs=[(call.args[0].copy(),call.kwargs.get('nearest',False)) for call in ocr.call_args_list]
            return result,inputs,materialized
        for cohort,source,kind,row,reads in records():
            with self.subTest(cohort=cohort,source=source):
                actual,inputs,selected=run(row,reads,True)
                expected,reference,full=run(row,reads,False)
                self.assertEqual(actual,expected)
                self.assertEqual(len(inputs),len(reference))
                for (a,an),(b,bn) in zip(inputs,reference):
                    self.assertEqual(an,bn)
                    np.testing.assert_array_equal(a,b)
                self.assertLessEqual(selected,full)
                totals['selected_group_masks']+=selected
                totals['full_group_masks']+=full
                totals['ocr_calls']+=len(inputs)
                totals['rows']+=1
        self.assertEqual(totals['rows'],49)
        self.assertLess(totals['selected_group_masks'],totals['full_group_masks'])
        print('SELECTED PALETTE PARITY:',dict(totals))
