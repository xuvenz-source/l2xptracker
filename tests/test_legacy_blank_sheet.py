"""No shared OCR process for a sheet containing only omitted yellow rows."""
import unittest
from unittest.mock import patch
import numpy as np
from tracker import legacy_ocr_rows

ITEM='You have obtained Iron Ore.'
EARNED='You have earned Varnish.'
XP='You have acquired 221 XP and 9 SP.'


class LegacyBlankSheetTests(unittest.TestCase):
    def test_all_yellow_skips_batch_but_preserves_repeated_events(self):
        rows=np.zeros((3,17,345,3),np.uint8)
        image=np.full((17,345),255,np.uint8)
        with patch('tracker.row_images',return_value=(image,True)),patch(
                'tracker.pytesseract.image_to_data',side_effect=AssertionError('blank batch')),patch(
                'tracker.single_ocr',side_effect=[ITEM,ITEM,EARNED,EARNED]) as isolated:
            self.assertEqual(list(legacy_ocr_rows(rows)),[('line',ITEM),('line',ITEM),('line',EARNED)])
            self.assertEqual(isolated.call_count,4)

    def test_all_yellow_unreadable_still_uses_independent_alternative(self):
        rows=np.zeros((1,17,345,3),np.uint8)
        image=np.full((17,345),255,np.uint8)
        with patch('tracker.row_images',return_value=(image,True)),patch(
                'tracker.pytesseract.image_to_data',side_effect=AssertionError('blank batch')),patch(
                'tracker.single_ocr',side_effect=['','Unreadable']) as isolated:
            self.assertEqual(list(legacy_ocr_rows(rows)),[('uncertain',' [alternative: Unreadable]')])
            self.assertEqual(isolated.call_count,2)

    def test_mixed_rows_keep_original_batch_dimensions_and_position(self):
        rows=np.zeros((2,17,345,3),np.uint8)
        image=np.full((17,345),255,np.uint8);image[4:13,20:80]=0
        # Fixed slot 1, not compressed to slot 0 after yellow omission.
        words=XP.split()
        data=dict(text=words,top=[(45+14)*4]*len(words),height=[12]*len(words))
        with patch('tracker.row_images',side_effect=[(image,True),(image,False)]),patch(
                'tracker.pytesseract.image_to_data',return_value=data) as batch,patch(
                'tracker.single_ocr',return_value=ITEM) as isolated:
            self.assertEqual(list(legacy_ocr_rows(rows)),[('line',ITEM),('line',XP)])
            batch.assert_called_once();isolated.assert_called_once()
            sheet=batch.call_args.args[0]
            self.assertEqual(sheet.size,((345+24)*4,(2*45+10)*4))
            self.assertTrue(np.asarray(sheet)[:45*4].min()==255)
