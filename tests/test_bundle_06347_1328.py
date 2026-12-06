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
