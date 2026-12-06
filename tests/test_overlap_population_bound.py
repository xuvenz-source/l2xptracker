"""Exact overlap parity, not a new acceptance threshold."""
import unittest
import numpy as np
from tracker import overlap


def original(old,new):
    n=len(old);scores=[]
    if n!=len(new) or n<3:return None
    old_counts=old.sum(axis=(1,2));new_counts=new.sum(axis=(1,2))
    for shift in range(n-1):
        ca=old_counts[shift:];cb=new_counts[:n-shift]
        shared=(old[shift:]&new[:n-shift]).sum(axis=(1,2))
        active=(ca+cb)>24
        if active.sum()<2:continue
        dice=2*shared[active]/(ca[active]+cb[active])
        score=float(np.mean(dice))
        if score>=.68 and (dice>=.55).mean()>=.75:
            if shift==0 and score>=1-.07:return 0
            scores.append((shift,score))
    if not scores:return None
    best=max(s for _,s in scores)
    return min(k for k,s in scores if s>=best-.07)


class PopulationBoundTests(unittest.TestCase):
    def test_structured_scrolls_with_sparse_repeated_and_changed_rows(self):
        rng=np.random.default_rng(6346)
        for n in (3,4,8,16,24):
            for seed in range(12):
                source=rng.random((n,12,90))<rng.uniform(.005,.4,(n,1,1))
                if seed%3==0:source[::3]=False
                if seed%4==0:source[1::3]=source[0]
                for shift in range(n-1):
                    new=np.concatenate((source[shift:],rng.random((shift,12,90))<.1))
                    if seed%2:new ^= rng.random(new.shape)<.025
                    self.assertEqual(overlap(source,new),original(source,new),(n,seed,shift))

    def test_blank_mismatched_and_nonboolean_inputs_keep_original_result(self):
        a=np.zeros((5,3,40),bool)
        self.assertIsNone(overlap(a,a))
        self.assertIsNone(overlap(a,a[:2]))
        rng=np.random.default_rng(6347)
        for dtype in (np.uint8,np.int16,np.int64):
            for _ in range(30):
                old=rng.integers(0,4,(7,4,30)).astype(dtype)
                new=np.concatenate((old[2:],old[:2]))
                self.assertEqual(overlap(old,new),original(old,new))

    def test_captured_reward_masks_and_shifted_views_preserve_decisions(self):
        from test_chat_native import samples
        from chat_style import palette_union,CUSTOM_COLOURS
        rows=[]
        for _,_,_,_,rgb in samples():
            mask=palette_union(rgb,CUSTOM_COLOURS,25)
            padded=np.zeros((40,2048),bool)
            h,w=mask.shape
            padded[:h,:w]=mask
            rows.append(padded)
        self.assertGreaterEqual(len(rows),3)
        old=np.stack(rows)
        for shift in range(min(len(rows)-1,8)):
            new=np.concatenate((old[shift:],old[:shift]))
            self.assertEqual(overlap(old,new),original(old,new))
            self.assertEqual(overlap(old[:,:,::2],new[:,:,::2]),original(old[:,:,::2],new[:,:,::2]))

    def test_stationary_fast_path_requires_two_active_rows_and_exact_pixels(self):
        from unittest.mock import patch
        old=np.zeros((6,4,40),bool)
        old[1,:,5:9]=True;old[3,:,8:12]=True
        with patch('tracker.np.array_equal',wraps=np.array_equal) as equal:
            self.assertEqual(overlap(old,old.copy()),0)
            equal.assert_called_once()
        old[3]=False
        with patch('tracker.np.array_equal',wraps=np.array_equal) as equal:
            self.assertEqual(overlap(old,old),original(old,old))
            equal.assert_not_called()
        old[3,:,8:12]=True
        new=old.copy();new[3,:,8:12]=False;new[3,:,18:22]=True
        self.assertEqual(overlap(old,new),original(old,new))

    def test_benchmark_reports_all_scenarios_with_exact_parity(self):
        from benchmark_recognition import capture_overlap_benchmark
        result=capture_overlap_benchmark(1)
        self.assertEqual(set(result['scenarios']),{'stationary','scroll1','scroll4','unrelated','blank','dense'})
        for scenario in result['scenarios'].values():
            self.assertTrue(scenario['identical'])
            self.assertEqual(scenario['cases'],16)
            self.assertGreaterEqual(scenario['original_ms_per_frame'],0)
            self.assertGreaterEqual(scenario['optimized_ms_per_frame'],0)
