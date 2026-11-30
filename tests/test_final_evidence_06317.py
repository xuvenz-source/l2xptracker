"""Final v0.63.17 live evidence; thresholded masks only, no game background."""
import base64
import json
import unittest
import zlib
from unittest.mock import patch

import numpy as np
from chat_style import CUSTOM_COLOURS
from small_reward import recognise
from item_words import recognise_item_words, recover_item_words
from tracker import configured_ocr_rows, parse

DATA = 'eNrtmlt2IjsMRefS33xItrDlsWTlo3CK+Q+hj2zXA4qCIoFcbif06qYA+bmPZNnutzfevb3td87v0o6D7P5oILwcDS/Fo9SvfD5mvHH9QWRpSPWrICgSB8OgMTG57BOlbJXElOVAPfckjpT2dOS810hOsxk6kuRRSUgdOdFkH6oh4xHNqifdF8OczNpphyY1MT4Eh1bLowgrN8OAGvti6K3GIwx974mOiX0vkkdDkWDjhaEzQ2uj/LUaMWKFYU7eDHNAefTRKtekZiSBGNV4GCYMJOoRhj4HDBSj9qlH+aN9UMHcCB5FYqI/77vNBPSzBHhGQLcSkCUBrgR4ScA1ArKdAG8kQBcJSCEg6ICbE0Ani6ERoA8jIIUApv4igXCBAH2dgBgBPxqqPyFwWCegAwFXhjGfWBgKl4mdEZDLBCidGT6SQO1jMxwIFEMx4yUBoUagKwQ6zEwh8EEDgXcwcK8Ri4rj3vSEtOoJT4xF93rCK8QiuRqLDvfGIrcai2RB4DtiES8JUCNA12JR9xqxiH92LIprsci/SiyK22PRK+VF3UvmRd8Wi/LlWETPXQ349mqwiEX5jljkHh+L4r8ai8KWWBQWsUgvxCIZYhG7ndNwdVGI9lt5xqPWN5kMuXzXeHCloDTS0dGOxzKY2fI22Vkoc3P7aUXRGUWTl4jHTBwo28gx8Iy+SeQQyLDalAXzFY/YlclQgYyyw7/EVn2BaFNr4rLJxmPDt7cHIZty2sPKNMKl7+sSiECE+jpn01JFwVYFO64EjaVak1UvpTvJ0RE/dU6twpitg5AGSh/RS+uF/Qy46A5atpIdrBCNW8lBP3Kun9Kkadm+t6ZtdnTqDsMK7eK5/FQGjl+NIVqzntUpwbDFJo3q7FivUmmwjRELjzopDcDWN/ERxMdz8Qk4BOmpNxkpNGjaCWiQMtRoA4mc4Sdg2k+aWnk5esxLH1PNxu6MIe8BrkbPcDUaXY3mrkY3XM0vXI2qq5VOTa5G11yNJ1ejpavR5GpUXW3QdnE1WrgaDa5Gk6vRg1yN7nU1WnG1BmvuamV2mqvR6GoGz9Ws31yNzlzNYPXV1UJ1NTJXy83V8sLVAOtfd7X34myztY106XBjzyzJwGyYnlryYOkEglhc5BvzrhQBOydDGcxrLUfzRQtVW9KTSk4EYQgTG9QeBtXevMoptSykVW0SSCbMoUw2IbhmX8qcukhZWYp7Vj3ZkmBBg5toTSmWAdQy6DVyEzeUOZaUw9SEjQFV3dUyHOlM+yft1ODSNDqWsXZoyFhq1lbKUCujVOZtXsbyrJP1AwJlqDSRrR8ROf2xxsSPYhBthcnCj5Hsc8qcRPz/SIA0FyCdC5BPBMhXBQgxfY8A5VSA9GkB8lcEmCcBhv+vAC0Ohtl5Q6Sru12mI/7YpudmagHlhMWRg58dORyG7ZaFAhQQnyP3KNf5MRfHFii5UBKEgA9oNkM1W04doOGkRQe26QnDMo+Ns7RlPrdl3rQKpW3ZdJnIqVZal1x0I6NSz7b5sJ7axjxQ0uJssunswX5ACsUYPhZhLLnzve8GHv1neawdQMx5hCs8dOJx+wzCeNBTeNCSBzcedZ8SSBsPWjuJmJ+KnvLoLvCgKzziHTxk9TjiOg838tAybq3hcOSx5USCa67feLjn8Rj3jTzsG6XykMrjxil1N/GQkYdFrfibvV1bPPU3e/sx2Rv9Zm8/N3vT+W2R3sgWIm87Ko82DZvuiwCvc5v+GwcsD7Lp9tpOs/PVK6OuHZfX1rctTWa5dmkks0sjO1UJm26wox1KTtdGJ3cWjyORzkjM04R8uJuEm0jwA0i4h5FYXmSX862NOduMRFiSoIeR2HJ/tCBxdoHkZlmYHmhjvmYktlwhfYHE6oX2SOLmLdJAol0jWYx6/wudHWaA'
AMOUNTS = {1: 97, 2: 97, 3: 97, 6: 139, 8: 108}
NAME = 'Recipe: Blue Diamond Necklace'
READS = [
    'You have obtained Recipe: Blue Ciamond Necklace.',
    'YOu have obtained Recipe: Blue Ciamiond Necklace,',
    'YOU haye obtained Recipe: Blue Ciamond Necklace,',
]


def rows():
    for i, masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row = np.zeros((18, 345, 3), np.uint8)
        levels = (230, 250) if i == 4 else (235, 245) if i in (5, 7) else (180, 195, 215)
        for (y, x, h, w, bits), level in zip(masks, levels):
            m = np.unpackbits(np.frombuffer(bytes.fromhex(bits), np.uint8), count=h*w).reshape(h, w).astype(bool)
            colour = (0, level, 0) if i == 4 else (level, 0, level) if i in (5, 7) else (level, level, 0)
            row[y:y+h, x:x+w][m] = colour
        yield i, row


class FinalEvidence06317Tests(unittest.TestCase):
    def test_rewards_without_ocr(self):
        for i, row in rows():
            if i == 4:
                continue
            with self.subTest(row=i):
                kind = 'adena' if i in AMOUNTS else 'xp'
                values = (AMOUNTS[i],) if kind == 'adena' else (292, 11)
                self.assertEqual(recognise(row, kind), values)
                with patch('tracker.single_ocr', side_effect=AssertionError('native reward should bypass OCR')):
                    result = list(configured_ocr_rows([row], CUSTOM_COLOURS, use_templates=True))
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0][0], 'template_line')
                expected = ('adena', 'You', 'Adena', values[0], 0) if kind == 'adena' else ('xp', 'You', 'XP / SP', 292, 11)
                self.assertEqual(parse(result[0][1]), expected)

    def test_recipe_and_conflicting_quantity(self):
        row = dict(rows())[4]
        line = 'You have obtained ' + NAME + '.'
        self.assertEqual(recognise_item_words(row), NAME)
        self.assertEqual(recover_item_words(row, READS), line)
        with patch('tracker.single_ocr', side_effect=READS):
            self.assertEqual(list(configured_ocr_rows([row], CUSTOM_COLOURS, use_templates=True)), [('template_line', line)])
        for conflict in ('You have obtained 2 ' + NAME + '.', 'You have obtained Blue Diamond Necklace.', 'You have obtained Recipe: Blue Diamond Ring.'):
            self.assertIsNone(recover_item_words(row, READS[:2] + [conflict]))
        self.assertIsNone(recognise_item_words(row[:, 26:]))
        self.assertIsNone(recognise_item_words(np.zeros_like(row)))

    def test_clipped_adena_is_not_a_reward(self):
        for i, row in rows():
            if i in AMOUNTS:
                self.assertIsNone(recognise(row[:, 26:], 'adena'))
