"""Cross-bundle replay: published 0.63.48 baseline and subsequent exact additions."""
import unittest
from collections import Counter
import numpy as np
from bundle_06347_1441_data import xp_cases,PARTIALS,NATIVE
from chat_native import colour_mask,parts,signature
from small_reward import recognise,small_xp_library
from xp_exact17 import recognise_fallback


class Final06347XPTests(unittest.TestCase):
    def test_new_cohort_correct_or_abstain_and_previous_successes_preserved(self):
        rows=list(xp_cases())
        self.assertEqual(tuple(s for s,_,_ in rows),PARTIALS+NATIVE)
        self.assertEqual(len({d for _,_,d in rows}),10)
        recovered=Counter()
        sig=('9x6',int('32286185d00260',16))
        for source,row,_ in rows:
            with self.subTest(source=source):
                small=recognise(row,'xp')
                padded,_=recognise_fallback(row)
                self.assertIn(small,(None,(559,25)))
                self.assertIn(padded,(None,(559,25)))
                result=small or padded
                if source in NATIVE or source in (1,3,7,9,10):self.assertEqual(result,(559,25))
                if source in PARTIALS:
                    mask=colour_mask(row,'xp',235)
                    a,b=parts(mask,5)[3];l,r=parts(mask[:,a:b],1)[-1]
                    self.assertEqual(signature(mask[:,a+l:a+r]),sig)
                    self.assertIn(sig,small_xp_library(235)['d:9'])
                    recovered['correct' if result else 'abstained']+=1
                gaps=[]
                if result is None:
                    from xp_exact17 import word_labels
                    for t in (235,245):
                        mask=colour_mask(row,'xp',t);words=parts(mask,5)
                        for i,label in ((0,'You'),(1,'have'),(2,'acquired'),(4,'XP'),(5,'and'),(7,'SP.')):
                            a,b=words[i];s=signature(mask[:,a:b])
                            if s not in small_xp_library(t).get('w:'+label,()):
                                gaps.append((t,label,s,sorted(word_labels(t).get(s,()))))
                        for i,label in ((3,'559'),(6,'25')):
                            a,b=words[i]
                            for (l,r),digit in zip(parts(mask[:,a:b],1),label):
                                s=signature(mask[:,a+l:a+r])
                                if s not in small_xp_library(t).get('d:'+digit,()):
                                    gaps.append((t,digit,s,sorted(word_labels(t).get(s,()))))
                print('1441 XP REPLAY:',source,small,padded,gaps)
                wrong=row.copy();wrong[:,:,1]=wrong[:,:,0];wrong[:,:,2]=0
                for bad in (np.zeros_like(row),row[:,24:],row[:,::-1],wrong):
                    self.assertIsNone(recognise(bad,'xp'))
                    self.assertIsNone(recognise_fallback(bad)[0])
        self.assertEqual(sum(recovered.values()),7)
        self.assertGreaterEqual(recovered['correct'],5)
        print('1441 XP PARTIAL RECOVERY:',dict(recovered))


    def test_sp_variant_has_cross_bundle_provenance_and_no_competing_label(self):
        import small_reward as small
        import xp_exact17 as exact
        from bundle_06346_1106_data import xp_cases as earlier
        from unittest.mock import patch
        sig=('9x14',int('79c20408112044312017005000417104',16))
        seen=[]
        for bundle,rows in (('1106',earlier()),('1441',xp_cases())):
            for source,row,_ in rows:
                mask=colour_mask(row,'xp',235)
                a,b=parts(mask,5)[-1]
                if signature(mask[:,a:b])==sig:seen.append((bundle,source))
        self.assertEqual(seen,[('1106',9),('1441',9),('1441',12)])
        self.assertEqual(exact.word_labels(235)[sig],{'w:SP.'})
        self.assertNotIn(sig,small.small_xp_library(245).get('w:SP.',()))
        for target in ('small_reward.merge_small_library','xp_exact17.verified'):
            try:
                small.small_xp_library.cache_clear()
                with patch(target,return_value={'w:XP':{sig}}):
                    self.assertNotIn(sig,small.small_xp_library(235).get('w:SP.',()))
            finally:
                small.small_xp_library.cache_clear()
                exact.digits.cache_clear();exact.word_labels.cache_clear()
