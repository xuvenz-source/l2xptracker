"""Preserve the original exact column grouping policy."""
import unittest
import numpy as np
from chat_native import parts,column_spans
from paired_reward_glyphs import word_layouts

def original(mask,gap):
    xs=np.flatnonzero(mask.any(0))
    return [(int(g[0]),int(g[-1])+1) for g in np.split(xs,np.where(np.diff(xs)>gap)[0]+1) if len(g)]

class ColumnSpanTests(unittest.TestCase):
    def test_original_parity_on_empty_dense_sparse_and_reversed_masks(self):
        rng=np.random.default_rng(6346)
        count=0
        for h in (9,12,17):
            for w in (0,1,65,128,345,2048):
                for density in (0,.02,.1,.5,1):
                    mask=rng.random((h,w))<density
                    for view in (mask,mask[:,::-1]):
                        xs=np.flatnonzero(view.any(0));diff=np.diff(xs)
                        for gap in (0,1,2,3,4,5,9):
                            expected=original(view,gap)
                            self.assertEqual(parts(view,gap),expected)
                            self.assertEqual(column_spans(xs,gap,differences=diff),expected)
                            count+=1
        self.assertEqual(count,1260)

    def test_word_layouts_match_original_policy_on_structured_masks(self):
        rng=np.random.default_rng(6347)
        for count,profile in ((5,'adena'),(8,'xp')):
            for _ in range(120):
                mask=np.zeros((12,345),bool)
                cursor=3
                for i in range(count):
                    width=int(rng.integers(2,21))
                    mask[:,cursor:cursor+width]=True
                    cursor+=width+int(rng.integers(1,12))
                expected=[]
                for gap in ((5,) if profile=='xp' else (4,5)):
                    spans=original(mask,gap)
                    if len(spans)==count and all(gap<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])) and spans not in expected:
                        expected.append(spans)
                self.assertEqual(word_layouts(mask,profile),expected)

    def test_native_vital_results_and_diagnostics_match_original_grouping(self):
        from unittest.mock import patch
        from vital_digits import decode,native_miss_evidence
        from test_native_vital_1536 import CASES as earlier
        from test_native_vital_1633 import CASES as final
        from test_vital_miss_evidence import gray_for
        def old_spans(xs,gap):
            return [(int(g[0]),int(g[-1])+1) for g in np.split(xs,np.where(np.diff(xs)>gap)[0]+1) if len(g)]
        for _,current,maximum,fraction,data in (*earlier,*final):
            gray=gray_for(data)
            variants=[gray,np.zeros_like(gray),gray[:,::-1]]
            edge=gray.copy();edge[0,0]=175;variants.append(edge)
            for sample in variants:
                def results():
                    return (decode(sample>=140,140),decode(sample>=175,175),
                            native_miss_evidence(sample,fraction),native_miss_evidence(sample,None))
                with patch('vital_digits.column_spans',side_effect=old_spans):
                    expected=results()
                self.assertEqual(results(),expected)

    def test_microbenchmark_reports_only_isolated_parity_and_timings(self):
        from benchmark_recognition import column_span_benchmark
        report=column_span_benchmark(1)
        self.assertEqual([r['gap'] for r in report['results']],[1,4,5])
        for result in report['results']:
            self.assertEqual(result['masks'],64)
            self.assertTrue(result['identical'])
            self.assertGreaterEqual(result['original_ms'],0)
            self.assertGreaterEqual(result['direct_ms'],0)
