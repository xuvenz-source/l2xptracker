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
