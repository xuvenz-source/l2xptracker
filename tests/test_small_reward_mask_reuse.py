import unittest
from unittest.mock import patch
import numpy as np
import small_reward as small
from snapshot_06346_1005_data import xp_cases,earlier_xp_cases
from yellow_stack_06346_data import cases
from test_chat_native import samples


def original(row,kind,allow_paired=True):
    exact=small.recognise_adena16(row) if kind=='adena' else small.recognise_xp16(row)
    if exact is not None:return exact
    results=[] if row.shape[0]==16 else [small.recognise_mask(small.colour_mask(row,kind,t),kind,t) for t in small.THRESHOLDS[kind]]
    if results and results[0] is not None and results[0]==results[1]:return results[0]
    if len({v for v in results if v is not None})>1:return None
    reader=small.recognise_small_xp_mask if kind=='xp' else small.recognise_small_adena_mask
    strict=[reader(small.colour_mask(row,kind,t),t) for t in small.THRESHOLDS[kind]]
    known=[v for v in results+strict if v is not None]
    if len(set(known))>1:return None
    if strict[0] is not None and strict[0]==strict[1]:return strict[0]
    if not allow_paired:return None
    candidate=small.paired_small_reward(row,kind)
    return candidate if candidate is not None and all(v==candidate for v in known) else None


class SmallRewardMaskReuseTests(unittest.TestCase):
    def test_original_decisions_and_at_most_two_masks(self):
        recorded=[('xp',row) for _,row in list(xp_cases())+list(earlier_xp_cases())]
        recorded.extend(('adena',row) for _,_,row,_ in cases())
        recorded.extend((kind,row) for _,kind,_,_,row in samples() if kind in ('xp','adena'))
        old_calls=new_calls=0
        for kind,row in recorded:
            for image in (row,np.zeros_like(row),row[:,::-1]):
                if not 11<=image.shape[0]<=40:continue
                for allow in (False,True):
                    with patch('small_reward.colour_mask',wraps=small.colour_mask) as build:
                        expected=original(image,kind,allow)
                        old_calls+=build.call_count
                    with patch('small_reward.colour_mask',wraps=small.colour_mask) as build:
                        self.assertEqual(small.recognise(image,kind,allow_paired=allow),expected)
                        self.assertLessEqual(build.call_count,2)
                        self.assertEqual(len({c.args[2] for c in build.call_args_list}),build.call_count)
                        new_calls+=build.call_count
        self.assertGreater(old_calls,new_calls)
        print('SMALL REWARD MASK BUILDS:',old_calls,'->',new_calls)
