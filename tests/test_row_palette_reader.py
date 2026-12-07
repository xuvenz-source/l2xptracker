"""Exact per-row palette ownership reuse, not OCR vote reuse."""
import unittest
from unittest.mock import patch
import numpy as np
import chat_style
from bundle_06348_1609_chat import cases


class RowPaletteReaderTests(unittest.TestCase):
    def assert_parity(self,row,colours):
        reader=chat_style.row_palette_reader(row,colours)
        for tolerance in (40,55,30,40,12):
            expected=chat_style._reference_masks(row,colours,tolerance)
            actual=reader(tolerance)
            self.assertEqual(list(actual),list(expected))
            for group in expected:
                np.testing.assert_array_equal(actual[group],expected[group])
                np.testing.assert_array_equal(chat_style.row_palette_mask(reader,tolerance,group),expected[group])
        self.assertEqual(chat_style.row_group(row,colours,_masks_for=reader),
                         chat_style.row_group(row,colours))

    def test_reference_parity_on_mixed_shared_and_single_palettes(self):
        rng=np.random.default_rng(6349)
        palettes=(chat_style.DEFAULT_COLOURS,chat_style.CUSTOM_COLOURS,
                  {'a':'#AA0099','b':'#9900AA','c':'#888888'},
                  {'a':'#112233','b':'#112233'},
                  {'a':'#010203','b':'#000000'})
        random=rng.integers(0,256,(19,345,3),dtype=np.uint8)
        # Exact distance boundaries and first-colour ties.
        edge=np.array([[[170,0,170],[169,0,169],[99,99,99],
                        [225,0,153],[200,0,153],[153,0,225]]],np.uint8)
        for palette in palettes:
            for row in (random,random[:,::-1],edge,random.astype(np.int16)):
                with self.subTest(palette=palette,dtype=row.dtype):
                    self.assert_parity(row,palette)

    def test_all_final_night_rows_match_independent_masks(self):
        count=0
        for source,kind,line,row,reads in cases():
            with self.subTest(source=source):
                self.assert_parity(row,chat_style.CUSTOM_COLOURS)
            count+=1
        self.assertEqual(count,28)

    def test_ownership_is_lazy_row_local_and_used_once(self):
        row=np.zeros((19,345,3),np.uint8)
        row[5:10,10:30]=(0,170,255)
        with patch('chat_style._pixel_ownership',wraps=chat_style._pixel_ownership) as ownership:
            reader=chat_style.row_palette_reader(row,chat_style.CUSTOM_COLOURS)
            ownership.assert_not_called()
            self.assertEqual(chat_style.row_group(row,chat_style.CUSTOM_COLOURS,_masks_for=reader),('consumable',))
            for tolerance in (40,55,30):reader(tolerance)
            self.assertEqual(ownership.call_count,1)
            changed=np.zeros_like(row)
            second=chat_style.row_palette_reader(changed,chat_style.CUSTOM_COLOURS)
            self.assertEqual(chat_style.row_group(changed,chat_style.CUSTOM_COLOURS,_masks_for=second),())
            self.assertEqual(ownership.call_count,2)

    def test_selected_path_does_not_materialize_all_group_masks(self):
        row=np.zeros((19,345,3),np.uint8)
        row[5:10,10:30]=(0,170,255)
        colours=chat_style.CUSTOM_COLOURS
        reference={t:chat_style.pixel_masks(row,colours,t) for t in (40,55,30)}
        reader=chat_style.row_palette_reader(row,colours)
        with patch('chat_style.pixel_masks',side_effect=AssertionError('full group matcher invoked')),patch(
                'chat_style._pixel_ownership',wraps=chat_style._pixel_ownership) as ownership:
            self.assertEqual(chat_style.row_group(row,colours,_masks_for=reader),('consumable',))
            self.assertEqual(dict((k,n) for n,k in reader.counts()),
                             {k:int(m.sum()) for k,m in reference[40].items()})
            for tolerance in (40,55,30):
                mask=chat_style.row_palette_mask(reader,tolerance,('consumable',))
                np.testing.assert_array_equal(mask,reference[tolerance][('consumable',)])
                mask[:]=False
                np.testing.assert_array_equal(chat_style.row_palette_mask(reader,tolerance,('consumable',)),
                                              reference[tolerance][('consumable',)])
                self.assertIsNone(chat_style.row_palette_mask(reader,tolerance,('unknown',)))
            self.assertEqual(ownership.call_count,1)

    def test_selected_reader_keeps_legacy_callable_and_tie_behaviour(self):
        row=np.zeros((12,100,3),np.uint8)
        row[2:6,5:15]=(255,0,255)
        row[6:10,20:30]=(0,255,0)
        colours=chat_style.CUSTOM_COLOURS
        reader=chat_style.row_palette_reader(row,colours)
        self.assertEqual(chat_style.row_group(row,colours,_masks_for=reader),())
        old=lambda tolerance:chat_style.pixel_masks(row,colours,tolerance)
        for t in (40,55,30):
            np.testing.assert_array_equal(chat_style.row_palette_mask(old,t,('xp',)),
                                          chat_style.row_palette_mask(reader,t,('xp',)))
