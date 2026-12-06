"""Colour mask reuse across independent item candidate and layout readers."""
import unittest
from unittest.mock import patch
import numpy as np
import shared_item as item
from bundle_06347_1328_green import cases as green
from yellow_stack_06346_data import cases as earlier
from yellow_stack_06346_1106_data import cases as latest


class ItemMaskReuseTests(unittest.TestCase):
    def test_recorded_and_invalid_rows_preserve_candidate_and_partial_results(self):
        rows=[('item',row) for _,_,row,_ in green()]
        rows.extend(('adena',row) for _,_,row,_ in earlier())
        rows.extend(('adena',row) for _,_,row,_,_ in latest())
        before=after=0
        for kind,row in rows:
            for image in (row,np.zeros_like(row),row[:,::-1]):
                with patch('shared_item._item_masks',wraps=item._item_masks) as build:
                    baseline=item.item_candidate_details(image,kind)
                    fields=item.partial_item_fields(image,kind)
                    before+=build.call_count
                with patch('shared_item._item_masks',wraps=item._item_masks) as build:
                    reader=item.item_mask_reader(image,kind)
                    layout=item.item_layout_reader(image,kind,_masks_for=reader)
                    build.assert_not_called()
                    self.assertEqual(item.item_candidate_details(image,kind,_masks_for=reader),baseline)
                    self.assertEqual(item.partial_item_fields(image,kind,_layout_for=layout),fields)
                    self.assertEqual(build.call_count,1)
                    after+=build.call_count
        self.assertEqual(before,2*after)
        print('SHARED ITEM MASK PREPARATIONS:',before,'->',after)

    def test_high_threshold_remains_lazy_and_replayed_masks_are_identical(self):
        row=next(green())[2]
        lo,hi=list(item._item_masks(row,'item'))
        visited=[]
        def source(row,kind):
            visited.append(0);yield lo
            visited.append(1);yield hi
        with patch('shared_item._item_masks',side_effect=source) as build:
            reader=item.item_mask_reader(row,'item')
            iterator=reader()
            self.assertIs(next(iterator),lo)
            iterator.close()
            self.assertEqual(visited,[0])
            first=list(reader())
            second=list(reader())
            self.assertIs(first[0],lo)
            self.assertIs(first[1],hi)
            self.assertIs(second[0],lo)
            self.assertIs(second[1],hi)
            self.assertEqual(visited,[0,1])
            build.assert_called_once()
            list(item.item_mask_reader(row,'item')())
            self.assertEqual(build.call_count,2)

    def test_failure_restarts_mask_preparation_without_caching_exception(self):
        lo=np.zeros((19,345),bool);hi=lo.copy()
        def failing():
            yield lo
            raise RuntimeError('transient')
        with patch('shared_item._item_masks',side_effect=[failing(),iter((lo,hi))]) as build:
            reader=item.item_mask_reader(None,'item')
            with self.assertRaisesRegex(RuntimeError,'transient'):list(reader())
            masks=list(reader())
            self.assertEqual(len(masks),2)
            self.assertIs(masks[0],lo)
            self.assertIs(masks[1],hi)
            self.assertEqual(build.call_count,2)
