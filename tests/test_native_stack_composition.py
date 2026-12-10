"""Native stack quantity isolation and existing retained quantity comparisons."""
import unittest
from unittest.mock import patch
import numpy as np
from glyph_core import unpack_mask
from targeted_glyph_training import OBSERVATIONS
from targeted_glyph_data import QUANTITY_VALIDATION
from native_item_composition import name_indexes
from native_stack_composition import quantity_indexes,quantity_details,inspect_stack
from test_compositional_item_engine import join_word
from test_reviewed_1053 import row
from shared_item import _item_layout_details


def number(text):
    groups={label:(h,w,l,r) for _,p,label,h,w,l,r in OBSERVATIONS if p=='item' and label.isdigit()}
    pieces=[]
    for c in text:
        h,w,l,r=groups[c]
        pieces.append(tuple(unpack_mask(bytes.fromhex(s),h,w) for s in (l,r)))
    return tuple(np.concatenate([part for i,p in enumerate(pieces) for part in
        ([np.zeros((9,2),bool),p[k]] if i else [p[k]])],axis=1) for k in (0,1))


def composed_stack(text='23',name='Vine.'):
    lo,hi,spans=_item_layout_details(row(1),'item')[0]
    pieces=[(lo[:,a:b],hi[:,a:b]) for a,b in spans[:3]]
    pieces.extend((number(text),join_word(name)))
    masks=tuple(np.concatenate([np.zeros((9,4),bool)]+[
        part for p in pieces for part in (p[k],np.zeros((9,5),bool))],axis=1) for k in (0,1))
    rgb=np.zeros((18,masks[0].shape[1],3),np.uint8)
    view=rgb[4:13];view[masks[0]]=(0,240,0);view[masks[1]]=(0,255,0)
    return rgb


class NativeStackTests(unittest.TestCase):
    def test_exact_digit_composition_and_profile_isolation(self):
        self.assertEqual(quantity_details(*number('23'),legacy_veto=False),(23,'verified'))
        self.assertEqual(quantity_details(*number('45'),legacy_veto=False),(45,'verified'))
        a,b,pairs=quantity_indexes(9,False)
        labels={label for bucket in pairs.values() for v in bucket.values() for label in v}
        self.assertEqual(labels,set('2345'))
        self.assertIsNone(quantity_details(*join_word('Vine.'),legacy_veto=False)[0])
        lo,hi=number('23');hi=hi.copy();hi[0,0]=not lo[0,0]
        # Explicit non-nesting is rejected before index access.
        hi[0,0]=True;lo=lo.copy();lo[0,0]=False
        self.assertIsNone(quantity_details(lo,hi,legacy_veto=False)[0])

    def test_composed_stack_and_failure_do_not_infer_quantity(self):
        provider=lambda h:name_indexes('item',h,None,False)
        rgb=composed_stack()
        context=[('You','strict'),('have','strict'),('obtained','strict')]
        with patch('native_stack_composition.contextual_details',side_effect=context):
            self.assertEqual(inspect_stack(rgb,provider,legacy_veto=False)['candidate'],('You','Vine',23))
        with patch('native_stack_composition.contextual_details',side_effect=context),patch(
                'native_stack_composition.quantity_details',return_value=(None,'no_common_segmentation')):
            result=inspect_stack(rgb,provider,legacy_veto=False)
            self.assertIsNone(result['candidate']);self.assertIsNone(result['quantity'])
        with patch('native_stack_composition.contextual_details',side_effect=context),patch(
                'native_stack_composition.decode_name',return_value=(None,'boundary')):
            result=inspect_stack(rgb,provider,legacy_veto=False)
            self.assertIsNone(result['candidate']);self.assertEqual(result['quantity'],23)
        with patch('native_stack_composition.contextual_details',side_effect=[('Other','strict')]):
            self.assertIsNone(inspect_stack(rgb,provider,legacy_veto=False)['candidate'])
        self.assertIsNone(inspect_stack(rgb[4:],provider,legacy_veto=False)['candidate'])

    def test_retained_quantity_cases_are_scored_without_training_on_them(self):
        seen=set()
        for source,label,h,w,l,r in QUANTITY_VALIDATION:
            low,high=(unpack_mask(bytes.fromhex(s),h,w) for s in (l,r))
            for veto in (False,True):
                actual,reason=quantity_details(low,high,legacy_veto=veto)
                self.assertIn(actual,(None,int(label)))
                print('native stack retained amount',source,veto,actual,reason)
            seen.add((h,w,l,r))
        self.assertEqual(len(seen),6)
