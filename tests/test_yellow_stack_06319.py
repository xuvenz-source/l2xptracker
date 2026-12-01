"""0.63.19 native yellow loot/currency replay; original foreground masks."""
import base64
import unittest
import zlib
from unittest.mock import patch

import numpy as np
from shared_item import item_candidate, corroborated
from tracker import configured_ocr_rows, parse
from chat_style import CUSTOM_COLOURS
from item_quantity import claim

FIXTURES = [
[5,"You have earned Skull.","eJxjYBhSQOAAAwuM3fCJQQiPUhYHBiYY26GRgROPUmbnjsbEE36Mh7s2PHzgMEmlAY/axSoOHUI+jRNUXE4KGAQKOeBRqsil4CIJVG6k5NLBb9GpgEepQKuAUsrkBzUnBe1cGO64TMCjlMOpQ1DJkEHBpWOCEoOWkgcepSxGPhwTJQ5IKLn4CDKZTFZpwK2UiU+Kxa3Hhr1XSfl44ye1Sfj8NbAAAN8LJyo=","eJxjYBhSQMCBgQXGbvjEIIRHKYsDAxOM7dDIwIlHKZNzR2PiCT/Gw10bHj5wmKTSgEftYhWHDiGPRgEVl04Bg0AhBzxKFbkUXDhBypVcOvg1OhXwKBVoFVBKmfyg5qSgnQvDHZcJeJRyOHUIKhkyKLh0TFBi0FLywKOUxciFY6JEg4CSi4cgk8hElQbcSpn4pFjcemzYe5WUjzU8UpuEz18DCwD+giUd"],
[7,"You have obtained 3 Animal Bone.","eJxjYBhSQOAAAwuYduBgYHD4wMLgwMDE3oBVKQtQCkRzKAAJBRZ2IMnIpIBVKbNzR2PiCT/G53seRRR8YGLqFjpj0Sj4tB2b2sUqDh1CPo2TMjiVUk6wMbp4CjI5dE5Sc8CiVJFLwUVSxaFVhGeikgtjo5BKR7NCRasQNjcItAoopUx+4NRl5DFficHhp5CLzwRlp84PWJRyOHUIKhkyKLoKqngIMii4dCqpeAgsdMEWCCxGPhwTJQ5IqnRMUuNoMHB0mSikwnFTKQGLWiZ+KRa3Hhv2ecaego8PfFBY5NFxif24oBw2fw0sAACWSDlw","eJxjYBhSQMCBgQVCczAwOBSwMDgwMLE3YFXKApQC0RwKQEKBhRlIMjIpYFXK7NzRmHjCj/HonkcRBR+YmLqFzlg0Ch5tx6Z2sYpDh5BH4yQNTiWXDjZGF09BJofGSSoOWJQqcim4cKo4tIqwTFRyYWgQUuloVKhoFcLmBoFWAaWUyQ+cuow85isxOPwUcvGZoOjU+QGLUg6nDkElQwZFV0EVD0EGBZdOJRUPgYUu2AKBxciFY6JEg6RKxyQVjgYFRpeJQiocN5UcsKhl4pNiceuxYZcz9hR8fOCDwiKPjkvsxwXlsPlrYAEAIBw2Iw=="],
[8,"You have obtained 100 Adena.","eJxjYBhSQOAAAwuYduBgYHBQeNzgoIBLKYsDAxOI5gCpUCiY5FAggEsps/OJxsQTfozP9zyKKPjA4SqgUfHocAN2tYtVHDqEfBonZXAqpZxgUeoQSTkpgMMNilwKLpIqDq0iPBOVXJgEXQSVXDoMcPirVUApZfIDpy4jj/lKjByL+CfauZzArpTDqUNQyZBB0VVQxUOQoSWQxWOCkguOIDDy4ZgocUBSpWOSGkeDkyeLiI+gkgNWpUz8UixuPTbs84w9BR8f+PC4ifPxiX4c/hpYAAD8wzSx","eJxjYBhSQMCBgQVCczAwOCg8bnBQwKWUxYGBCURzgFQoFExyKBDApZTJuaMx8YQf49E9jyIKPnC4CmhUPDrcgF3tYhWHDiGfxkkZnEouHSxKHSIuJwVwuEGRS8GFU8WhVYRnopILk6ALI1CHAQ5/tQoopUx+4NRl5DFfiZFjEf9EO5cT2JVyOHUIKhkyKLoKqngIMrQEsnhMUHLBEQRGLhwTJQ5IqnRMUuFocPJkEPEQVHLAHgR8UixuPTbscsaego8PfHjcxPn4RC8Ofw0sAAASrTKZ"],
[9,"You have obtained 103 Adena.","eJxjYBhSQOAAAwuYduBgYHBQeN6gIIBLKYsDAxOI5lAAEgoFFxQsOHApZXY+0Zh8wo/x+Z5HEQUfOFwMRGwKEw9gV7vYxKFDyKdxUganUsoJFiUDLqOUDhxuUORScJFUcWgV4Zmo5MIkyMMBpCRw+KtVQCll8gOnLiOP+UqMHE3sJ+Yr1WBXyuHUIahkyKDoKqjiIcjQ4sgEpJRwBIGxD8dkiQOSKh2T1DganBybuNQ4JipgVcrEL8fi3mPDPs/4pODjAx+eN7J8fOI+AbuxAwsAY1MzhQ==","eJxjYBhSQOAAAwuYduBgYHBQeN6gIIBLKYsDAxOI5lAAEgoFExQsOHApZXY+0Zh4wo/x6J5HEQUfOFwERGwKEw9gV7tYxaFDyKdxUganUsoJFiUDLqWUDhxuUORScJFUcWgV4Zmo5MIkyMMApCRw+KtVQCll8gOnLiOP+UqMHE3sJ+YrpWBXyuHUIahkyKDoKqjiIcjQ4sgEpJRwBIGRD8dEiQOSKh2T1DganBwZuFQ4JipgVcrEL8fi3mPDPs/YU/DxgQ/PG1k+PnGbgN3YgQUAdiUxuQ=="]
]

def rows():
    for index,line,lo,hi in FIXTURES:
        row=np.zeros((16,345,3),np.uint8)
        for threshold,data in ((180,lo),(255,hi)):
            m=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(data)),np.uint8),count=16*345).reshape(16,345).astype(bool)
            row[m]=(threshold,threshold,0)
        yield index,line,row

class YellowStackTests(unittest.TestCase):
    def test_complete_item_and_cash_masks(self):
        for index,line,row in rows():
            candidate=item_candidate(row,'adena')
            if index in (5,7):
                self.assertEqual(candidate,(line,claim(line)))
                self.assertIsNone(item_candidate(row[:,26:],'adena'))
            else:
                self.assertIsNone(candidate)
            self.assertIsNone(item_candidate(row))

    def test_real_stack_three_read_gate_and_conflicts(self):
        _,line,row=list(rows())[1]
        reads=['You haye obtained 3 Animal Bone,','You heave obtained 3 Animal Bone,','You have obtained 3 Animal Bone,']
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads) as ocr:
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(parse(result[0][1]),('item','You','Animal Bone',3,0))
            self.assertEqual(ocr.call_count,3)
        for false in ('You have obtained 2 Animal Bone.','You have obtained Animal Bone.','You have obtained 3 Adena.','Other has obtained 3 Animal Bone.'):
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=false):
                result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertTrue(result[0][0].startswith('uncertain'),result)

    def test_skull_prefix_corroboration(self):
        _,line,row=next(rows())
        reads=['You haye earned Skull,','You heave earned Skull,','You have examed Skull.']
        self.assertEqual(corroborated(item_candidate(row,'adena'),reads),line)
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',line)])
        self.assertIsNone(corroborated(item_candidate(row,'adena'),[reads[0],reads[1],'You have examed Spine.']))
