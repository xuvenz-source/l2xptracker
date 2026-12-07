"""Offline parity for preprocessing only; does not grant recognition authority."""
import unittest
from unittest.mock import patch
import numpy as np
import glyph_core
from chat_glyphs import glyph_index
from vitals import vital_masks,vital_signature,ocr_mask_inputs
from bundle_06348_1457_vitals import cases


def reference_vital_masks(bar):
    w=bar.shape[1];a=bar[:,max(0,w//2-50):min(w,w//2+50)].astype(np.int16)
    r,g,b=a.transpose(2,0,1)
    minimum=np.minimum(np.minimum(r,g),b)
    neutral=np.maximum(np.maximum(r,g),b)-minimum
    gray=(r.astype(np.int32)*299+g.astype(np.int32)*587+b.astype(np.int32)*114)//1000
    tight=neutral<=45;loose=neutral<=80
    return tuple((minimum>=t)&tight for t in (115,140,100))+tuple((gray>=t)&loose for t in (140,175))


def reference_spellings(mask,index,ordered_widths):
    if mask.ndim!=2 or mask.shape[0] not in (9,12) or not 1<=mask.shape[1]<=128:
        return ()
    ink=mask.any(0);end=len(ink)
    if not ink[0] or not ink[-1]:return ()
    widths=sorted(index) if ordered_widths else tuple(index)
    ends=ink & ~np.r_[ink[1:],False]
    following=glyph_core.next_ink_columns(ink)
    def paths(recurse,start):
        if start==end:return ('',)
        found=[]
        for width in widths:
            stop=start+width
            if stop>end:
                if ordered_widths:break
                continue
            if not ends[stop-1]:continue
            labels=index[width].get(np.packbits(mask[:,start:stop]).tobytes(),())
            if not labels:continue
            nxt=following[stop]
            if stop<end and not 1<=nxt-stop<=3:continue
            for label in labels:
                for tail in recurse(recurse,nxt):
                    candidate=label+tail
                    if candidate in found:continue
                    found.append(candidate)
                    if len(found)>1:return tuple(found)
        return tuple(found)
    return glyph_core.memoized_paths(paths,0)


class OfflinePreprocessingTests(unittest.TestCase):
    def assert_vital_parity(self,bar):
        expected=reference_vital_masks(bar)
        for actual,wanted in zip(vital_masks(bar),expected):
            np.testing.assert_array_equal(actual,wanted)
        w=bar.shape[1]
        crop=bar[:,max(0,w//2-50):min(w,w//2+50)]
        packed=tuple(np.packbits(m).tobytes() for m in expected)
        key=('raw',crop.shape,crop.tobytes()) if any(m.sum()<20 for m in expected) else (expected[0].shape,*packed)
        self.assertEqual(vital_signature(bar),key)
        unpacked,actual_packed=ocr_mask_inputs(bar,key)
        self.assertEqual(actual_packed,packed)
        for actual,wanted in zip(unpacked,expected):
            np.testing.assert_array_equal(actual,wanted)

    def test_vital_masks_on_recorded_and_strided_crops(self):
        count=0
        for cohort,kind,pair,ends,gray,masks in cases():
            rgb=np.repeat(gray[:,:,None],3,axis=2)
            self.assert_vital_parity(rgb)
            # A coloured background deliberately changes the neutral mask.
            coloured=rgb.copy()
            coloured[::2,::2,0]=255
            self.assert_vital_parity(coloured)
            count+=1
        self.assertEqual(count,19)
        rng=np.random.default_rng(6350)
        for h,w in ((5,65),(14,101),(26,512)):
            rgb=rng.integers(0,256,(h,w,3),dtype=np.uint8)
            for bar in (rgb,rgb[:,::-1],rgb[:,::2],rgb.astype(np.int16)-30,rgb.astype(np.float32)+.75):
                self.assert_vital_parity(bar)

    def test_vital_mask_boundaries(self):
        # Exact byte RGB arithmetic on every pair of channels at each
        # important luminance, minimum and neutral-spread boundary.
        values=np.arange(256,dtype=np.uint8)
        a,b=np.meshgrid(values,values,indexing='ij')
        for fixed in (0,44,45,46,79,80,81,99,100,101,114,115,116,139,140,141,174,175,176,255):
            for axis in range(3):
                channels=[a,b]
                channels.insert(axis,np.full_like(a,fixed))
                rgb=np.stack(channels,axis=-1)
                for offset in range(0,256,80):
                    self.assert_vital_parity(rgb[:,offset:offset+80])

    def test_glyph_paths_match_reference_on_corpus_and_joined_controls(self):
        rng=np.random.default_rng(6350)
        examined=0
        for height in (9,12):
            index=glyph_index(height)
            glyphs=[]
            for width,variants in index.items():
                for key in variants:
                    mask=np.unpackbits(np.frombuffer(key,np.uint8),count=height*width).reshape(height,width).astype(bool)
                    glyphs.append(mask)
                    for ordered in (False,True):
                        self.assertEqual(glyph_core.distinct_spellings(mask,index,ordered_widths=ordered),
                                         reference_spellings(mask,index,ordered))
                    examined+=1
            eligible=[m for m in glyphs if m[:,0].any() and m[:,-1].any()]
            for _ in range(120):
                a,b=(eligible[int(rng.integers(len(eligible)))] for i in range(2))
                gap=int(rng.integers(1,7))
                word=np.concatenate((a,np.zeros((height,gap),bool),b),axis=1)
                for sample in (word,word[:,::-1]):
                    for ordered in (False,True):
                        self.assertEqual(glyph_core.distinct_spellings(sample,index,ordered_widths=ordered),
                                         reference_spellings(sample,index,ordered))
        self.assertGreater(examined,100)

    def test_impossible_gap_does_not_pack_or_consult_glyph(self):
        mask=np.zeros((9,7),bool);mask[2:6,0]=True;mask[2:6,-1]=True
        index={1:{np.packbits(mask[:,:1]).tobytes():{'a','b'}}}
        with patch('glyph_core.np.packbits',wraps=np.packbits) as pack:
            self.assertEqual(glyph_core.distinct_spellings(mask,index),())
            pack.assert_not_called()
        # Same spelling on distinct segmentation paths is still allowed by
        # the pooled reader, unlike the profile-paired reader.
        mask=np.zeros((9,3),bool);mask[2:6,0]=True;mask[2:6,2]=True
        index={1:{np.packbits(mask[:,:1]).tobytes():{'a'}},
               3:{np.packbits(mask).tobytes():{'aa'}}}
        self.assertEqual(glyph_core.distinct_spellings(mask,index),('aa',))

    def test_unpack_mask_matches_original_count_padding_and_ownership(self):
        rng=np.random.default_rng(6350)
        for h,w in ((1,1),(9,7),(12,12),(14,100),(26,512)):
            count=h*w
            packed=rng.integers(0,256,(count+7)//8+1,dtype=np.uint8).tobytes()
            for source in (packed,packed[:-2],packed[:1]):
                expected=np.unpackbits(np.frombuffer(source,np.uint8),count=count).reshape(h,w).astype(bool)
                raw=np.unpackbits(np.frombuffer(source,np.uint8),count=count)
                with patch('glyph_core.np.unpackbits',return_value=raw) as unpack:
                    actual=glyph_core.unpack_mask(source,h,w)
                    unpack.assert_called_once()
                self.assertEqual(actual.dtype,np.bool_)
                np.testing.assert_array_equal(actual,expected)
                self.assertTrue(np.shares_memory(actual,raw))
                self.assertTrue(actual.flags.c_contiguous)
            # Mutating a caller-owned unpacked mask cannot mutate packed
            # immutable bytes or any subsequent independent decode.
            changed=glyph_core.unpack_mask(packed,h,w)
            expected=changed.copy()
            changed[:]=False
            np.testing.assert_array_equal(glyph_core.unpack_mask(packed,h,w),expected)
