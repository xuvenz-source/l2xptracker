"""Exact shared reward pixels; independent readers retain their own gates."""
import unittest
from collections import Counter
from unittest.mock import patch
import numpy as np
import chat_native
import small_reward
import xp_exact17
import numeric_templates
from verified_rewards_06330 import recognise as exact_reward
from bundle_06348_1609_chat import cases


class RewardMaskReuseTests(unittest.TestCase):
    def test_reward_readers_match_direct_masks_on_final_evidence(self):
        checked=0
        for source,kind,line,row,reads in cases():
            if kind not in ('xp','adena'):continue
            for pixels in (row,np.zeros_like(row),row[:,::-1]):
                with self.subTest(source=source,kind=kind):
                    readers=[lambda m:small_reward.recognise(pixels,kind,_mask_for=m),
                             lambda m:exact_reward(pixels,kind,_mask_for=m),
                             lambda m:chat_native.recognise(pixels,kind,_mask_for=m),
                             lambda m:numeric_templates.recognise(pixels,kind,_mask_for=m)]
                    if kind=='xp':readers.append(lambda m:xp_exact17.recognise_fallback(pixels,_mask_for=m))
                    direct=lambda t:chat_native.colour_mask(pixels,kind,t)
                    expected=[reader(direct) for reader in readers]
                    with patch('chat_native.colour_mask',wraps=chat_native.colour_mask) as mask:
                        shared=chat_native.reward_mask_reader(pixels,kind)
                        self.assertEqual([reader(shared) for reader in readers],expected)
                        self.assertTrue(all(n==1 for n in Counter(c.args[2] for c in mask.call_args_list).values()))
                    strict=numeric_templates.strict_reward(pixels,kind)
                    reused=numeric_templates.strict_reward(pixels,kind,_mask_for=shared)
                    if strict is None:self.assertIsNone(reused)
                    else:
                        self.assertEqual(strict[0],reused[0])
                        for a,b in zip(strict[1],reused[1]):np.testing.assert_array_equal(a,b)
                    checked+=1
        self.assertEqual(checked,54)

    def test_large_strict_threshold_equivalence_and_dtype_guard(self):
        rng=np.random.default_rng(6349)
        rgb=rng.integers(0,256,(19,345,3),dtype=np.uint8)
        rgb[0,:8]=[(v,0,v) for v in (174,175,176,179,180,181,182,255)]
        for kind in ('xp','adena'):
            for pixels in (rgb,rgb[:,:,::-1],rgb.astype(np.int16),rgb.astype(float)+.5):
                with patch('numeric_templates.match_mask',return_value=(1,2) if kind=='xp' else (1,)) as match:
                    numeric_templates.recognise(pixels,kind)
                    expected=[c.args[0].copy() for c in match.call_args_list]
                    match.reset_mock()
                    numeric_templates.recognise(pixels,kind,_mask_for=chat_native.reward_mask_reader(pixels,kind))
                    actual=[c.args[0] for c in match.call_args_list]
                    self.assertEqual(len(expected),len(actual))
                    for a,b in zip(expected,actual):np.testing.assert_array_equal(a,b)

    def test_profile_isolation_and_failed_mask_retry(self):
        rgb=np.zeros((19,80,3),np.uint8)
        rgb[4,5]=(255,0,255);rgb[4,6]=(255,255,0)
        xp=chat_native.reward_mask_reader(rgb,'xp')
        cash=chat_native.reward_mask_reader(rgb,'adena')
        with patch('chat_native.colour_mask',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):xp(235)
        self.assertTrue(xp(235)[4,5]);self.assertFalse(xp(235)[4,6])
        self.assertTrue(cash(195)[4,6]);self.assertFalse(cash(195)[4,5])
        self.assertIs(xp(235),xp(235))
        with self.assertRaises(ValueError):cash(235)

    def test_shadow_readers_reuse_geometry_without_sharing_decisions(self):
        import paired_reward_glyphs as paired
        import expanded_reward_shadow as expanded
        from chat_glyphs import reward_candidate
        from shared_item import _item_masks
        checked=0
        for source,kind,line,row,reads in cases():
            if kind not in ('xp','adena'):continue
            direct=(paired.candidate_details(row,kind),expanded.candidate_details(row,kind),
                    reward_candidate(row,kind))
            with patch('paired_reward_glyphs._reward_geometry',wraps=paired._reward_geometry) as geometry,patch('chat_native.colour_mask',wraps=chat_native.colour_mask) as mask:
                shared=chat_native.reward_mask_reader(row,kind)
                layout=paired.reward_geometry_reader(row,kind,_mask_for=shared)
                actual=(paired.candidate_details(row,kind,_geometry_for=layout),
                        expanded.candidate_details(row,kind,_geometry_for=layout),
                        reward_candidate(row,kind,_mask_for=shared))
                self.assertEqual(actual,direct)
                self.assertEqual(geometry.call_count,1)
                self.assertTrue(all(n==1 for n in Counter(c.args[2] for c in mask.call_args_list).values()))
            if kind=='adena':
                for a,b in zip(_item_masks(row,kind),(shared(v) for v in (180,195))):
                    np.testing.assert_array_equal(a,b)
            checked+=1
        self.assertEqual(checked,18)

    def test_shadow_geometry_exception_is_retryable_and_abstention_is_cached(self):
        import paired_reward_glyphs as paired
        row=np.zeros((19,80,3),np.uint8)
        reader=paired.reward_geometry_reader(row,'xp')
        with patch('paired_reward_glyphs._reward_geometry',side_effect=[RuntimeError('test'),(None,'glyph_height')]) as build:
            with self.assertRaises(RuntimeError):reader()
            self.assertEqual(reader(),(None,'glyph_height'))
            self.assertEqual(reader(),(None,'glyph_height'))
            self.assertEqual(build.call_count,2)

    def test_large_trim_and_groups_match_original_coordinate_search(self):
        rng=np.random.default_rng(6349)
        for shape in ((12,7),(19,345),(0,4),(4,0),(1,1)):
            for mask in (np.zeros(shape,bool),np.ones(shape,bool),rng.random(shape)>.8):
                y,x=np.nonzero(mask)
                result=numeric_templates.trim(mask)
                if not len(x):self.assertIsNone(result)
                else:np.testing.assert_array_equal(result,mask[y.min():y.max()+1,x.min():x.max()+1])
                xs=np.flatnonzero(mask.any(0))
                for gap in (1,3,4,5):
                    expected=[(int(g[0]),int(g[-1])+1) for g in np.split(xs,np.where(np.diff(xs)>gap)[0]+1)] if len(xs) else []
                    self.assertEqual(numeric_templates.groups(mask,gap),expected)

    def test_ocr_uint8_conversion_preserves_pixels_and_resampling(self):
        from tracker import ocr_mask_image,padded
        rng=np.random.default_rng(6349)
        for shape in ((19,345),(12,7),(1,1)):
            for mask in (np.zeros(shape,bool),np.ones(shape,bool),rng.random(shape)>.8):
                expected=np.where(mask,0,255).astype(np.uint8)
                actual=ocr_mask_image(mask)
                self.assertEqual(actual.dtype,np.uint8)
                np.testing.assert_array_equal(actual,expected)
                for nearest in (True,False):
                    np.testing.assert_array_equal(np.asarray(padded(actual,nearest=nearest)),
                                                  np.asarray(padded(expected,nearest=nearest)))

    def test_reviewed_numeric_audit_reuses_exact_geometry_and_preserves_each_candidate(self):
        from reviewed_native_audit import numeric_comparison,status
        from paired_reward_glyphs import candidate_details,audit_reward_tokens
        import paired_reward_glyphs as paired
        from tracker import parse
        checked=0
        for source,kind,line,row,reads in cases():
            if kind not in ('xp','adena'):continue
            event=parse(line)
            expected=(event[3],event[4]) if kind=='xp' else (event[3],)
            value,reason=candidate_details(row,kind)
            tokens,layout=audit_reward_tokens(row,kind)
            with patch('paired_reward_glyphs._reward_geometry',wraps=paired._reward_geometry) as build:
                actual=numeric_comparison(row,kind,event)
            self.assertEqual(build.call_count,1)
            self.assertEqual(actual['paired'],status(value,expected))
            self.assertEqual(actual['paired_reason'],reason)
            self.assertEqual(actual['layout'],layout)
            positions=(3,6) if kind=='xp' else (3,)
            expected_tokens=[] if tokens is None else [
                dict(position=i,status=status(tokens[i][0],str(n)),reason=tokens[i][1])
                for i,n in zip(positions,expected)]
            self.assertEqual(actual['numeric_tokens'],expected_tokens)
            checked+=1
        self.assertEqual(checked,18)

    def test_all_native_numeric_threshold_orders_preserve_exact_pixels(self):
        from itertools import permutations
        rng=np.random.default_rng(6355)
        rgb=rng.integers(0,256,(19,345,3),dtype=np.uint8)
        for kind,thresholds in (('xp',(176,181,235,245)),('adena',(176,180,181,195))):
            for image in (rgb,rgb[:,::-1]):
                expected={t:chat_native.colour_mask(image,kind,t) for t in thresholds}
                for order in permutations(thresholds):
                    reader=chat_native.reward_mask_reader(image,kind)
                    for threshold in order:
                        result=reader(threshold)
                        np.testing.assert_array_equal(result,expected[threshold])
                        self.assertIs(result,reader(threshold))
                    for a,b in zip(thresholds,thresholds[1:]):
                        self.assertFalse(np.shares_memory(reader(a),reader(b)))
                        self.assertFalse(np.any(reader(b)&~reader(a)))

    def test_numeric_threshold_reuse_preserves_custom_and_nonbyte_builders(self):
        rgb=np.zeros((19,345,3),np.uint8)
        for kind,thresholds in (('xp',(176,181,245)),('adena',(176,181,195))):
            lo,mid,hi=thresholds
            with patch('chat_native.colour_mask',wraps=chat_native.colour_mask) as direct:
                reader=chat_native.reward_mask_reader(rgb,kind)
                reader(hi);reader(lo);reader(mid)
                self.assertEqual([c.args[2] for c in direct.call_args_list],[hi,lo])
            with patch('chat_native.colour_mask',wraps=chat_native.colour_mask) as custom:
                reader=chat_native.reward_mask_reader(rgb,kind,_make=custom)
                reader(lo);reader(hi)
                self.assertEqual([c.args[2] for c in custom.call_args_list],[lo,hi])
            with patch('chat_native.colour_mask',wraps=chat_native.colour_mask) as direct:
                reader=chat_native.reward_mask_reader(rgb.astype(np.int16),kind)
                reader(lo);reader(hi)
                self.assertEqual([c.args[2] for c in direct.call_args_list],[lo,hi])
