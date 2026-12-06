"""One immutable blue mask set, with independent reader authority."""
import unittest
from unittest.mock import patch
from collections import Counter
import numpy as np
import chat_native
from shared_consumable import candidate_details
from verified_rewards_06330 import recognise as exact_reward
from bundle_06348_1609_chat import cases
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS


class BlueMaskReuseTests(unittest.TestCase):
    def test_all_final_blue_readers_match_uncached_thresholds(self):
        count=0
        for source,kind,line,row,reads in cases():
            if kind!='shot':continue
            for pixels in (row,np.zeros_like(row),row[:,::-1]):
                with self.subTest(source=source):
                    direct=lambda t:chat_native.colour_mask(pixels,'shot',t)
                    readers=(lambda m:candidate_details(pixels,_mask_for=m),
                             lambda m:exact_reward(pixels,'shot',_mask_for=m),
                             lambda m:chat_native.recognise(pixels,'shot',_mask_for=m),
                             lambda m:chat_native.recognise_small_shot(pixels,_mask_for=m))
                    expected=[reader(direct) for reader in readers]
                    with patch('chat_native.colour_mask',wraps=chat_native.colour_mask) as masks:
                        shared=chat_native.shot_mask_reader(pixels)
                        self.assertEqual([reader(shared) for reader in readers],expected)
                        calls=Counter(call.args[2] for call in masks.call_args_list)
                        self.assertTrue(all(n==1 for n in calls.values()),calls)
                    count+=1
        self.assertEqual(count,30)

    def test_row_scope_and_retry_after_failure(self):
        first=np.zeros((16,60,3),np.uint8)
        second=first.copy();second[5,5]=(0,170,255)
        reader=chat_native.shot_mask_reader(first)
        with patch('chat_native.colour_mask',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):reader(230)
        self.assertFalse(reader(230).any())
        self.assertIs(reader(230),reader(230))
        self.assertTrue(chat_native.shot_mask_reader(second)(230)[5,5])
        with self.assertRaises(ValueError):reader(42)

    def test_pipeline_native_and_ocr_readers_share_row_masks(self):
        checked=0
        for source,kind,line,row,reads in cases():
            if kind!='shot':continue
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads or AssertionError('native control invoked OCR')),patch('chat_native.colour_mask',wraps=chat_native.colour_mask) as masks:
                output=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(output),1)
                outcome,text=output[0]
                if outcome in ('line','template_line'):
                    self.assertEqual(parse(text),parse(line))
                else:self.assertEqual(outcome,'uncertain:consumable')
                calls=Counter(call.args[2] for call in masks.call_args_list if call.args[1]=='shot')
                self.assertTrue(all(n==1 for n in calls.values()),calls)
                checked+=1
        self.assertEqual(checked,10)

    def test_blue_unsigned_fast_path_is_exhaustively_pixel_equivalent(self):
        # All possible red/blue byte combinations, including the precise
        # brightness/chroma boundaries and both sides of green's cutoff.
        r,b=np.indices((256,256),dtype=np.uint8)
        rgb=np.empty((256,256,3),np.uint8)
        rgb[:,:,0]=r;rgb[:,:,2]=b
        for green in (0,119,120,255):
            rgb[:,:,1]=green
            signed=rgb.astype(np.int16)
            rr,gg,bb=signed.transpose(2,0,1)
            for threshold in (0,180,208,209,230,235,245,250,255,256):
                expected=(rr<90)&(gg>=120)&(bb>=threshold)&(bb-rr>=120)
                np.testing.assert_array_equal(chat_native.colour_mask(rgb,'shot',threshold),expected)
                np.testing.assert_array_equal(chat_native.colour_mask(signed,'shot',threshold),expected)

    def test_shared_ink_bounds_matches_coordinate_reference(self):
        from glyph_core import ink_bounds
        from verified_rewards_06330 import ink_bounds as reward_bounds
        self.assertIs(reward_bounds,ink_bounds)
        rng=np.random.default_rng(6349)
        for shape in ((9,135),(12,139),(19,345),(1,1),(0,15),(15,0)):
            for mask in (np.zeros(shape,bool),np.ones(shape,bool),rng.random(shape)>.8):
                y,x=np.where(mask)
                expected=(int(y.min()),int(y.max())+1,int(x.min()),int(x.max())+1) if len(y) else None
                self.assertEqual(ink_bounds(mask),expected)
