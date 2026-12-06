"""Replay the new 299 XP evidence without relaxing any acceptance rule."""
import unittest
import numpy as np
from bundle_06347_1328_data import xp_cases,PARTIALS,NATIVE
from chat_native import colour_mask,parts,signature
import small_reward as small
import xp_exact17 as exact

class Bundle1328Tests(unittest.TestCase):
    def test_exact_geometry_and_reward_decisions(self):
        rows=list(xp_cases())
        self.assertEqual(tuple(s for s,_,_ in rows),PARTIALS+NATIVE)
        self.assertEqual(len({digest for _,_,digest in rows}),9)
        for source,row,_ in rows:
            with self.subTest(source=source):
                actual=(small.recognise(row,'xp'),exact.recognise_padded(row))
                self.assertTrue(all(v in (None,(299,13)) for v in actual))
                if source!=4:self.assertEqual(actual[0],(299,13))
                missing=[]
                for t in (235,245):
                    mask=colour_mask(row,'xp',t)
                    words=parts(mask,5)
                    self.assertEqual(len(words),8)
                    lib=small.small_xp_library(t)
                    for i,label in ((3,'299'),(6,'13')):
                        a,b=words[i]
                        spans=parts(mask[:,a:b],1)
                        self.assertEqual(len(spans),len(label))
                        for (l,r),digit in zip(spans,label):
                            sig=signature(mask[:,a+l:a+r])
                            labels=sorted(k for k,v in lib.items() if sig in v)
                            self.assertTrue(not labels or 'd:'+digit in labels)
                            if labels!=['d:'+digit]:
                                missing.append((t,digit,sig,labels,sorted(exact.digits(t).get(sig,()))))
                    for i,label in ((0,'You'),(1,'have'),(2,'acquired'),(4,'XP'),(5,'and'),(7,'SP.')):
                        a,b=words[i]
                        sig=signature(mask[:,a:b])
                        if sig not in lib.get('w:'+label,()):
                            missing.append((t,label,sig,sorted(exact.word_labels(t).get(sig,()))))
                print('1328 XP AUDIT:',source,actual,missing)
                wrong=row.copy();wrong[:,:,1]=wrong[:,:,0];wrong[:,:,2]=0
                for bad in (np.zeros_like(row),row[:,24:],wrong,row[:,::-1]):
                    self.assertIsNone(small.recognise(bad,'xp'))
                    self.assertIsNone(exact.recognise_padded(bad))


    def test_repeated_nine_provenance_and_collision_veto(self):
        from unittest.mock import patch
        sig=('9x6',int('32286185d00260',16))
        self.assertNotIn(sig,small.small_xp_library(245).get('d:9',()))
        observed=[]
        for source,row,_ in xp_cases():
            mask=colour_mask(row,'xp',235)
            a,b=parts(mask,5)[3]
            for l,r in parts(mask[:,a:b],1):
                if signature(mask[:,a+l:a+r])==sig:observed.append(source)
        self.assertEqual(set(observed),set(PARTIALS))
        self.assertEqual(len(observed),11)
        self.assertEqual(exact.word_labels(235)[sig],{'d:9'})
        for target in ('small_reward.merge_small_library','xp_exact17.verified'):
            try:
                small.small_xp_library.cache_clear()
                with patch(target,return_value={'d:0':{sig}}):
                    self.assertNotIn(sig,small.small_xp_library(235).get('d:9',()))
            finally:
                small.small_xp_library.cache_clear()
                exact.digits.cache_clear()
                exact.word_labels.cache_clear()

    def test_recovered_partials_bypass_ocr_in_configured_pipeline(self):
        from unittest.mock import patch
        from tracker import configured_ocr_rows,parse
        from chat_style import CUSTOM_COLOURS
        for source,row,_ in xp_cases():
            if source not in PARTIALS or source==4:continue
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('native XP should bypass OCR')) as ocr:
                outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(outcomes),1)
                self.assertEqual(outcomes[0][0],'template_line')
                self.assertEqual(parse(outcomes[0][1]),parse('You have acquired 299 XP and 13 SP.'))
                ocr.assert_not_called()
