"""Accepted live chat rows must remain native and exact on mask replay."""
import unittest
from unittest.mock import patch
from collections import Counter
from bundle_06348_1457_chat import cases
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS


class Bundle06348ChatTests(unittest.TestCase):
    def test_native_accepted_rows_remain_exact(self):
        counts=Counter()
        for source,kind,line,row in cases():
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('native replay should bypass OCR')) as ocr:
                outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(outcomes),1)
                self.assertEqual(outcomes[0][0],'template_line')
                # Visible game text uses a hyphen; canonical tracker event
                # uses a space. Preserve the original fixture transcript.
                expected=('consumable','You','Spiritshot: No Grade',1,0) if kind=='shot' else parse(line)
                self.assertIsNotNone(expected)
                self.assertEqual(parse(outcomes[0][1]),expected)
                ocr.assert_not_called()
                counts[kind]+=1
        self.assertEqual(counts,{'xp':3,'adena':6,'shot':1})
