"""Latest v0.63.7 failure rows, reduced to two colour masks per row."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from small_reward import recognise
from chat_native import recognise_small_shot
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS

DATA='eNrtWk2P2jAQ/S+cfZivJJPfgjigrNHeWqk99Of3jR22pNpl2y50AzgSkZn42ZM3L4PHYbvltPnxdZO2W0uiiSUJedo4xSG0OLyY1AcytIZqNJgyUYbRXsHMJiOfSMSOmJ4Y5viqjNakY3RQV85mo/Wcy4RGbBg2owPgFWPiNKJV4GVoEmDKRa6YCRguHY4YJu8qZgwHzSUwxULoYgUXGAsMjBNGmDFirhlzzJiD1EljHnAwzpgYZ3jBVJMt5qmYcI1PMDFPvR+zPlyz0hyp+lYIliWGDJwpPeGCYtBMasp7BWbgPS4cPBccPZUOAx+CEn41MH99XAez2aVPFyCdCpB+FyAvBMhnBYjPZQVIbwjQlgKkfxYgf0SA0y8B9rcrwB0kKGnz7fnL9zkdWhoTawcxFtlAAVRDHLfWy9EEWXKRZj1VjrxEcDYBIsyTRgO5yXPnqpMD1ceAljmzW5BcguaQiDsLvo1URRRn94gmsSPCgggIR0DF0DlboBAUzwNc6mgvNiBeUCqN5qAep5E1x5jh0h4y8Ph04R2SryAHRYSrSMp9OCaf3dBwgaUogBUyy/GoILwKaU0K74SddDK13geZn+az/Nkl+aNT/qjyR5U/WvJHZ/ijI398Cf6o8keVPzrlr6+pJvjjE/5wD8FfL1WM2sTYxLgWMVoT4/tiHFYlRlqZGOliYuyONYveQ83iV6lZqNUs/6Fm0bupWdg/R4CtZvlgzdK3X+b2y7yWZeLQxHhrNcv9itHvamv7T5aJ0paJbWv7zWUita3tx10mju09X0uGLRm2ZNiSYdoyPWSdwq1OWWOdwnzTaqRH3MK53zd9vP4/QVDbw7lqbpzW8qpv9xNW814U'

def rows():
    for i,kind,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((16,349,3),np.uint8)
        levels=(235,245) if kind=='xp' else (230,250)
        for (y,x,h,w,bits),level in zip(masks,levels):
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][mask]=(level,0,level) if kind=='xp' else (0,170,level)
        yield i,kind,row

class Evidence0637Tests(unittest.TestCase):
    def test_exact_replay_and_rejection(self):
        for i,kind,row in rows():
            with self.subTest(row=i):
                reader=(lambda a:recognise(a,'xp')) if kind=='xp' else recognise_small_shot
                self.assertEqual(reader(row),(321,12) if kind=='xp' else True)
                self.assertFalse(reader(np.zeros_like(row)))
                self.assertFalse(reader(row[:,25:]))
                altered=row.copy();altered[:,132:136]=0
                self.assertFalse(reader(altered))
    def test_pipeline_replays_twelve_failures(self):
        for i,kind,row in rows():
            with self.subTest(row=i):
                reads=['Use Soulshot: Hi Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Heo Grade,']
                with patch('tracker.single_ocr',side_effect=reads if kind=='shot' else AssertionError('verified XP should bypass OCR')):
                    expected='You have acquired 321 XP and 12 SP.' if kind=='xp' else 'Use Soulshot: No Grade.'
                    self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',expected)])
