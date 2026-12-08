"""Exact green-mask equivalence, without broadening Sweeper's hue."""
import unittest
import numpy as np
import chat_native
import shared_item
from item_words import recognise_item_words
from party_item_suffix import recognise_details
from verified_rewards_06330 import recognise as verified


class GreenMaskReuseTests(unittest.TestCase):
    def test_all_green_red_blue_byte_combinations_at_boundaries(self):
        r,b=np.indices((256,256),dtype=np.uint8)
        row=np.empty((256,256,3),np.uint8);row[:,:,0]=r;row[:,:,2]=b
        for g in (0,119,229,230,249,250,255):
            row[:,:,1]=g
            read=chat_native.green_mask_reader(row)
            signed=row.astype(np.int16)
            rr,gg,bb=signed.transpose(2,0,1)
            for threshold in (230,250):
                actual=read(threshold)
                np.testing.assert_array_equal(actual,(gg>=threshold)&(rr<90)&(bb<90)&(gg-rr>=120)&(gg-bb>=120))
                self.assertIs(actual,read(threshold))
            self.assertIsNone(chat_native.green_mask_reader(signed))
            for a,b in zip(shared_item._item_masks(row,'item'),(read(t) for t in (230,250))):
                np.testing.assert_array_equal(a,b)

    def test_readers_preserve_evidence_and_abstention(self):
        from bundle_06348_1538_data import cases
        count=0
        for source,kind,line,row,reads in cases():
            if kind!='item':continue
            for pixels in (row,np.zeros_like(row),row[:,::-1]):
                shared=chat_native.green_mask_reader(pixels)
                readers=(recognise_details,recognise_item_words,
                         chat_native.recognise_wisdom_chain,chat_native.recognise_wisdom_necklace,
                         chat_native.recognise_blue_diamond_recipe)
                for reader in readers:
                    self.assertEqual(reader(pixels),reader(pixels,_mask_for=shared))
                self.assertEqual(verified(pixels,'item'),verified(pixels,'item',_mask_for=shared))
                self.assertEqual(shared_item.item_candidate_details(pixels,'item'),
                                 shared_item.item_candidate_details(pixels,'item',_masks_for=lambda:(shared(t) for t in (230,250))))
                count+=1
        self.assertGreater(count,0)

    def test_separate_rows_and_sweeper_hue(self):
        first=np.zeros((19,100,3),np.uint8);first[5,8]=(95,255,95)
        second=first.copy();second[5,8]=(89,255,89)
        a=chat_native.green_mask_reader(first);b=chat_native.green_mask_reader(second)
        self.assertFalse(a(230)[5,8]);self.assertTrue(b(230)[5,8])
        self.assertTrue(((first[:,:,1]>=230)&(first[:,:,0]<100)&(first[:,:,2]<100))[5,8])
        with self.assertRaises(ValueError):a(229)

    def test_green_threshold_reuse_preserves_high_first_and_low_first_paths(self):
        rng=np.random.default_rng(831)
        for row in (rng.integers(0,256,(19,345,3),dtype=np.uint8),
                    np.full((19,345,3),(89,249,89),dtype=np.uint8)):
            for pixels in (row,row[:,::-1]):
                r,g,b=pixels.transpose(2,0,1)
                expected={t:(g>=t)&(r<90)&(b<90) for t in (230,250)}
                for order in ((230,250),(250,230),(250,),(230,)):
                    read=chat_native.green_mask_reader(pixels)
                    for threshold in order:
                        result=read(threshold)
                        np.testing.assert_array_equal(result,expected[threshold])
                        self.assertIs(result,read(threshold))
                    if len(order)==2:
                        self.assertFalse(np.any(read(250)&~read(230)))
                        np.testing.assert_array_equal(read(230),expected[230])
                        self.assertFalse(np.shares_memory(read(230),read(250)))
