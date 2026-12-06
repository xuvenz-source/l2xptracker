"""Independent pre-optimization paired segmentation oracle."""
import unittest
from functools import lru_cache
from unittest.mock import patch
import numpy as np
from paired_glyphs import THRESHOLDS,profile_index,decode_masks_with_index
from chat_glyph_data import GLYPHS_06344,GLYPHS_06344_EXTENDED
from test_chat_glyphs import mask,FIXTURES


def original(low,high,profile,max_gap,lookup):
    h,w=low.shape
    ink=low.any(0);strong=high.any(0)
    if not (ink[0] and ink[-1] and strong[0] and strong[-1]):
        return None,'boundary'
    a,b=(lookup(profile,t,h) for t in THRESHOLDS[profile])
    widths=sorted(a.keys() & b.keys())
    @lru_cache(None)
    def paths(start):
        if start==w:return ((),)
        if not strong[start]:return ()
        found=[]
        for width in widths:
            stop=start+width
            if stop>w:break
            if not strong[stop-1] or (stop<w and ink[stop]):continue
            one=a[width].get(np.packbits(low[:,start:stop]).tobytes())
            if not one:continue
            two=b[width].get(np.packbits(high[:,start:stop]).tobytes())
            if not two:continue
            common=one & two
            if not common:continue
            ambiguous=len(one)!=1 or one!=two
            nxt=stop
            while nxt<w and not ink[nxt]:nxt+=1
            if stop<w and not 1<=nxt-stop<=max_gap:continue
            for tail in paths(nxt):
                path=((start,stop,min(common)),)+tail
                if ambiguous:return (path,path)
                found.append(path)
                if len(found)>1:return tuple(found)
        return tuple(found)
    result=paths(0)
    paths.cache_clear()
    if not result:return None,'no_common_segmentation'
    if len(result)!=1:return None,'ambiguous_segmentation'
    return ''.join(label for _,_,label in result[0]),'verified'


class PairedSearchParityTests(unittest.TestCase):
    def test_captured_words_and_character_observations(self):
        records=list(FIXTURES)+[x[1:] for x in (*GLYPHS_06344,*GLYPHS_06344_EXTENDED)]
        seen=set()
        for profile,label,h,w,lo,hi in records:
            key=(profile,h,w,lo,hi)
            if key in seen:continue
            seen.add(key)
            a,b=mask(lo,h,w),mask(hi,h,w)
            for low,high in ((a,b),(a,a),(a,np.zeros_like(b)),(a[:,::-1],b[:,::-1])):
                for gap in (3,4):
                    expected=original(low,high,profile,gap,profile_index)
                    self.assertEqual(decode_masks_with_index(low,high,profile,gap,profile_index),expected)
        self.assertGreater(len(seen),30)

    def test_ambiguity_and_spacing_across_synthetic_indexes(self):
        one=np.ones((9,1),bool);bits=np.packbits(one).tobytes()
        for gap in range(1,7):
            word=np.concatenate((one,np.zeros((9,gap),bool),one),axis=1)
            whole=np.packbits(word).tobytes()
            good={1:{bits:{'l'}}}
            joined={1:{bits:{'l'}},word.shape[1]:{whole:{'ll'}}}
            conflict={1:{bits:{'l','I'}},word.shape[1]:{whole:{'ll'}}}
            for a,b in ((good,good),(joined,joined),(joined,conflict),(conflict,good)):
                lookup=lambda p,t,h:a if t==230 else b
                for maximum in (3,4):
                    expected=original(word,word,'item',maximum,lookup)
                    self.assertEqual(decode_masks_with_index(word,word,'item',maximum,lookup),expected)

    def test_impossible_spacing_is_rejected_before_glyph_packing(self):
        one=np.ones((9,1),bool)
        word=np.concatenate((one,np.zeros((9,5),bool),one),axis=1)
        index={1:{np.packbits(one).tobytes():{'l'}}}
        with patch('paired_glyphs.np.packbits',wraps=np.packbits) as pack:
            self.assertEqual(decode_masks_with_index(word,word,'item',4,lambda *args:index),(None,'no_common_segmentation'))
            pack.assert_not_called()

    def test_shared_label_lookup_keeps_disjoint_and_ambiguous_evidence(self):
        from paired_glyphs import matching_labels
        word=np.ones((9,1),bool);key=np.packbits(word).tobytes()
        for left,right in (({'l'},{'I'}),({'l','I'},{'l'}),({'l'},{'l'})):
            with patch('paired_glyphs.np.packbits',wraps=np.packbits) as pack:
                self.assertEqual(matching_labels(word,word,0,1,{key:left},{key:right}),(left,right))
                pack.assert_called_once()
        with patch('paired_glyphs.np.packbits',wraps=np.packbits) as pack:
            self.assertEqual(matching_labels(word,word.copy(),0,1,{key:{'l'}},{key:{'l'}}),({'l'},{'l'}))
            self.assertEqual(pack.call_count,2)

    def test_shared_word_geometry_does_not_relax_threshold_or_anchor_policy(self):
        from paired_glyphs import nested_word_masks,paired_word_details,partial_word_pattern
        word=np.ones((9,2),bool)
        masks,reason=nested_word_masks(word,word)
        self.assertIsNone(reason)
        self.assertIs(masks[0],masks[1])
        for low,high,reason in ((word[:8],word[:8],'geometry'),
                                (word,word[:,:1],'geometry'),
                                (np.zeros_like(word),word,'non_nested')):
            self.assertEqual(paired_word_details(low,high,'item'),(None,reason))
            self.assertIsNone(partial_word_pattern(low,high,'item'))
        self.assertEqual(paired_word_details(word,word,'unknown'),(None,'unsupported_profile'))
        self.assertEqual(paired_word_details(word,word,'item',max_gap=5),(None,'geometry'))

    def test_partial_anchor_disjoint_known_labels_are_not_unknown_ink(self):
        from paired_glyphs import partial_word_pattern,partial_word_prefix
        glyph=np.ones((9,1),bool)
        unknown=np.zeros((9,2),bool);unknown[0,:]=True
        gap=np.zeros((9,1),bool)
        word=np.concatenate((glyph,gap,glyph,gap,unknown),axis=1)
        key=np.packbits(glyph).tobytes()
        with patch('paired_glyphs.profile_index',return_value={1:{key:{'a'}}}):
            self.assertEqual(partial_word_prefix(word,word,'item'),'aa')
            self.assertEqual(partial_word_pattern(word,word,'item'),'aa?')
        with patch('paired_glyphs.profile_index',side_effect=lambda p,t,h:{1:{key:{'a' if t==230 else 'b'}}}):
            self.assertIsNone(partial_word_prefix(word,word,'item'))
            self.assertIsNone(partial_word_pattern(word,word,'item'))
