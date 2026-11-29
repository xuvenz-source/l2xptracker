import unittest
from unittest.mock import patch
import numpy as np
from tracker import recover_no_grade_soulshot, configured_ocr_rows, parse
from chat_style import DEFAULT_COLOURS


class LiveSoulshotAliasTests(unittest.TestCase):
    reads=('Use Soulshot: Nio Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Ao Grade,')

    def test_exact_reported_ocr_evidence(self):
        recovered=recover_no_grade_soulshot(self.reads)
        self.assertEqual(recovered,'Use Soulshot: No Grade.')
        self.assertEqual(parse(recovered),('consumable','You','Soulshot: No Grade',1,0))

    def test_single_alias_and_broken_prefix_are_insufficient(self):
        self.assertIsNone(recover_no_grade_soulshot((self.reads[0],self.reads[2],'')))

    def test_different_grade_or_consumable_blocks_recovery(self):
        for other in ('Use Soulshot: D Grade.','Use Soulshot: A Grade.','Use Spiritshot: No Grade.','Use Healing Potion.'):
            with self.subTest(other=other):
                self.assertIsNone(recover_no_grade_soulshot((*self.reads[:2],other)))

    def test_blue_row_recovers_once_without_native_templates(self):
        row=np.zeros((20,150,3),dtype=np.uint8)
        mask=np.zeros(row.shape[:2],dtype=bool)
        mask[4:10,4:100]=True
        with patch('tracker.row_group',return_value=('consumable',)),patch('tracker.pixel_masks',return_value={('consumable',):mask}),patch('tracker.single_ocr',side_effect=self.reads),patch('tracker.recognise_small_shot',return_value=False),patch('tracker.tahoma_active',return_value=False):
            result=list(configured_ocr_rows([row],DEFAULT_COLOURS,use_templates=False))
        self.assertEqual(result,[('line','Use Soulshot: No Grade.')])
