"""Colour OCR fallback and explicit native calibration crop export."""
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
from PIL import Image
from leveling import read_number_ocr
from region_editor import RegionEditor
from player_frame import fit_player_geometry
from test_depleted_player_frame import sample

def filled_crop():
    # Synthetic broad lavender background and neutral glyph-like strokes.
    # OCR outputs are mocked; this checks arbitration, not real accuracy.
    rgb=np.zeros((14,80,3),np.uint8)
    rgb[2:12,2:78]=(110,110,140)
    for x in range(14,55,8):
        rgb[4:10,x:x+3]=200
    return Image.fromarray(rgb)

class ColourFallbackTests(unittest.TestCase):
    def test_isolated_consensus_recovers_unknown_percent(self):
        with patch('pytesseract.image_to_string',side_effect=['','','','83.33%','83.33%','']) as read:
            self.assertEqual(read_number_ocr(filled_crop(),'percent'),Decimal('83.33'))
            self.assertEqual(read.call_count,6)

    def test_neutral_masks_do_not_override_conflict(self):
        for reads in (
            ['83.33%','83.38%',''],
            ['83.38%','','','83.33%','83.33%',''],
            ['','','','83.33%','83.33%','83.38%'],
            ['','','','83.3%','83.3%','83.3%'],
            ['','','','8333%','8333%','8333%'],
            ['','','','83.33%','',''],
        ):
            with self.subTest(reads=reads),patch('pytesseract.image_to_string',side_effect=reads):
                self.assertIsNone(read_number_ocr(filled_crop(),'percent'))

    def test_clipped_neutral_mask_does_not_vote(self):
        a=np.array(filled_crop());a[0,20]=255
        with patch('pytesseract.image_to_string',side_effect=['','','']) as read:
            self.assertIsNone(read_number_ocr(Image.fromarray(a),'percent'))
            self.assertEqual(read.call_count,3)

    def test_export_is_exact_native_fitted_crop(self):
        frame=Image.fromarray(sample())
        shot=Image.new('RGB',(400,200));shot.paste(frame,(12,16))
        editor=RegionEditor.__new__(RegionEditor)
        editor.shot=shot;editor.regions={'frame':dict(left=12,top=16,width=frame.width,height=frame.height)}
        editor.win=Mock();editor.info=Mock()
        expected=fit_player_geometry(np.asarray(frame))[0]['percent']
        x,y,w,h=(expected[k] for k in ('left','top','width','height'))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'xp.png'
            with patch('region_editor.filedialog.asksaveasfilename',return_value=str(path)):
                editor.export_xp_crop()
            with Image.open(path) as exported:
                self.assertEqual(exported.size,(w,h))
                self.assertTrue(np.array_equal(np.asarray(exported),np.asarray(frame.crop((x,y,x+w,y+h)))))
        self.assertEqual(set(editor.regions),{'frame'})

    def test_export_cancel_does_not_write_or_change_binding(self):
        editor=RegionEditor.__new__(RegionEditor)
        editor.shot=filled_crop();editor.regions={'percent':dict(left=0,top=0,width=80,height=14)}
        editor.win=Mock();editor.info=Mock()
        with patch('region_editor.filedialog.asksaveasfilename',return_value=''),patch('PIL.Image.Image.save') as save:
            editor.export_xp_crop()
        save.assert_not_called()
        self.assertEqual(editor.regions['percent']['width'],80)
