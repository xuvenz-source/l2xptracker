import hashlib
import unittest
import numpy as np
from bundle_06346_1106_data import xp_cases
from chat_native import colour_mask,parts,signature
import small_reward as small
import xp_exact17 as exact


class Bundle1106Tests(unittest.TestCase):
    def test_original_geometry_and_mask_digests(self):
        for source,row,digest in xp_cases():
            self.assertEqual(row.shape,(19,345,3))
            masks=[colour_mask(row,'xp',t) for t in (235,245)]
            self.assertEqual(hashlib.sha256(b''.join(np.packbits(m).tobytes() for m in masks)).hexdigest(),digest)
            self.assertFalse(np.any(masks[1]&~masks[0]))
            self.assertEqual(parts(masks[0],5),parts(masks[1],5))

    def test_native_reward_audit_and_successful_controls(self):
        for source,row,_ in xp_cases():
            with self.subTest(source=source):
                actual=(small.recognise(row,'xp'),exact.recognise_padded(row))
                for value in actual:
                    self.assertIn(value,(None,(236,9)))
                if source in (15,16):
                    self.assertIn((236,9),actual)
                gaps=[]
                for t in (235,245):
                    mask=colour_mask(row,'xp',t)
                    words=parts(mask,5)
                    library=small.small_xp_library(t)
                    for i,label in ((3,'236'),(6,'9')):
                        a,b=words[i]
                        body=mask[:,a:b]
                        spans=parts(body,1)
                        self.assertEqual(len(spans),len(label))
                        for (left,right),digit in zip(spans,label):
                            sig=signature(body[:,left:right])
                            choices=sorted(k for k,v in library.items() if sig in v)
                            self.assertTrue(not choices or 'd:'+digit in choices,(source,t,digit,sig,choices))
                            if choices!=['d:'+digit]:
                                gaps.append((t,digit,sig,choices,sorted(exact.digits(t).get(sig,()))))
                    for i,label in ((0,'You'),(1,'have'),(2,'acquired'),(4,'XP'),(5,'and'),(7,'SP.')):
                        a,b=words[i]
                        sig=signature(mask[:,a:b])
                        choices=sorted(k for k,v in library.items() if sig in v)
                        if choices!=['w:'+label]:
                            gaps.append((t,label,sig,choices,sorted(exact.word_labels(t).get(sig,()))))
                print('1106 XP AUDIT:',source,actual,gaps)

    def test_clipped_and_wrong_hue_do_not_authorize_reward(self):
        for source,row,_ in xp_cases():
            wrong=row.copy()
            wrong[:,:,1]=wrong[:,:,0];wrong[:,:,2]=0
            for bad in (np.zeros_like(row),row[:,24:],wrong):
                self.assertIsNone(small.recognise(bad,'xp'))
                self.assertIsNone(exact.recognise_padded(bad))


    def test_repeated_six_is_exact_and_scoped(self):
        sig=('9x6',int('19002c82185030',16))
        upper=('9x6',int('19002c82184030',16))
        baseline=small.merge_small_library('xp',235,small.XP_SMALL_GLYPHS)
        self.assertFalse(any(sig in v for v in baseline.values()))
        for data in (exact.verified(235),exact.historical()[235]):
            self.assertFalse(any(sig in v for v in data.values()))
        self.assertEqual(exact.word_labels(235).get(sig),{'d:6'})
        self.assertEqual(exact.digits(235).get(sig),{'6'})
        self.assertEqual(exact.digits(245).get(upper),{'6'})
        self.assertNotIn(sig,small.small_xp_library(245).get('d:6',set()))
        for source,row,_ in xp_cases():
            if source not in (1,6,7,9):continue
            for threshold,expected in ((235,sig),(245,upper)):
                mask=colour_mask(row,'xp',threshold)
                a,b=parts(mask,5)[3]
                l,r=parts(mask[:,a:b],1)[-1]
                self.assertEqual(signature(mask[:,a+l:a+r]),expected)

    def test_six_collision_veto_and_cache_reset(self):
        from unittest.mock import patch
        sig=('9x6',int('19002c82185030',16))
        try:
            for label in ('d:8','w:SP.'):
                small.small_xp_library.cache_clear()
                with patch('small_reward.merge_small_library',return_value={label:{sig}}):
                    self.assertNotIn(sig,small.small_xp_library(235).get('d:6',set()))
        finally:
            small.small_xp_library.cache_clear()
            exact.digits.cache_clear()
            exact.word_labels.cache_clear()

    def test_clean_partials_recovered_without_ocr(self):
        from unittest.mock import patch
        from tracker import configured_ocr_rows,parse
        from chat_style import CUSTOM_COLOURS
        for source,row,_ in xp_cases():
            if source not in (1,6):continue
            with self.subTest(source=source):
                self.assertEqual(exact.recognise_padded(row),(236,9))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('native reward should bypass OCR')) as ocr:
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                self.assertEqual(parse(result[0][1]),parse('You have acquired 236 XP and 9 SP.'))
                ocr.assert_not_called()


    def test_historical_six_consolidation_avoids_padded_fallback(self):
        from unittest.mock import patch
        sig=('9x6',int('19002c82184030',16))
        for threshold in (235,245):
            # This form was already exact in the historical padded index.
            old_sources=(exact.verified(threshold),exact.historical()[threshold])
            self.assertEqual({label for data in old_sources for label,variants in data.items() if sig in variants},{'d:6'})
            self.assertEqual({label for label,variants in small.small_xp_library(threshold).items() if sig in variants},{'d:6'})
        for source,row,_ in xp_cases():
            if source in (1,6,15,16):
                self.assertEqual(small.recognise(row,'xp'),(236,9),source)
        try:
            for t in (235,245):
                for label in ('d:8','w:SP.'):
                    small.small_xp_library.cache_clear()
                    with patch('small_reward.merge_small_library',return_value={label:{sig}}):
                        self.assertNotIn(sig,small.small_xp_library(t).get('d:6',set()))
        finally:
            small.small_xp_library.cache_clear()
            exact.digits.cache_clear()
            exact.word_labels.cache_clear()
