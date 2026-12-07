"""Visually checked 0.63.49 07:55 UTC chat foregrounds; training evidence."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from chat_native import colour_mask
from verified_rewards_06330 import recognise
from tracker import configured_ocr_rows,parse

DATA='eNrtmkty2zAMhu/itRcACFHgWTJZ0DQ1XbWL9v5TgPJDcSNHdORM7ZAzeUCSYeg3zU8A8fKC203c559xs91AG483xNtvOtv6L4+HECBkPTLaVYOKQzzZfPwXwQkk9Zkn77l0YMTEDDvITD1Apn3ukZKT3mKM+tPBgKmTvspth0HjVceBPEMKjoEDOtIjBEGjJUmhXFIVLEiHJkQqLyWJ4FkCkgkr4vQUmw2+7vNST4IWXRiAkC145kH9gPQZBAeiPkkIVV5ZPTFoNCii4UV9D41aj5iwduMWuEqkds0s0Nh8eVXSm0wWqAkLRdhy4yRBig5VwvawV/Uce8w6nQYMUd9iUEPngc5YRpd6vZXI7ev9jKOh5kFRA9dQI3dDjb8FNXRv1LChBgtqaIIaGBFxG2r4hBqaoEYFOaCmTodHQ834qsRn1NARNVxQA6uhJp5Rww01T4ya1+0LbTe/f/z606jzmIPpCJ+yEq70RaWRMr44lBsAM7eQZxSlhO+jS84lv4pbYYuwoMVWWAFZR9iC2hEtZVFfR1hMQ0GL+YXo8krCon1QWFhrtFzricakpAOzBVbxi6KPGYoWZi97SA6TtK9xS3Da+NaoofuhBtdGDRxQA+uiBlZHjTwMao7584gaWA81+gwzQY001Hy7BMe1LZyHHle2cHp9kHRpun4sXx3n62pAXpe3g1m3aGLEPK2ruUldzRY2kUETH+NSx3rh0oX+Ygtnf9zCUcNppMzJLH1QF7Ha0PKlfG4LB5KIS0yFc1ZsohiXM3K2rqZ/USVSq3CJsOuWM3K2rlaE7fQQF34g7HZL58LlFo4bpTSpMeyAfbF0yukFKq4sFbaXSV0tDS7k0xaOztjs1NlQuKQicyuutQynjf8CNfTlqOFPoGZ2C2dETaYJapa6fX8Lp3QLrIEa/krUwP1RE2MNama2cPTMCTVQjZr5boGCGjmhRhpqnjPDCS3DedYMZ+wcQLih0PRB50AQTDfU8C4ynMG97RzQU3qBk10lzeaa1HzpHFBLLygQqtLhgya1fKi46fnKKuC1zgHFWS6Wq6tlXu8csMypWKGuMvZOk1o6N6mRR1XWFR3qhO2VKoqd9E6GYzNWSC+w863g1jKcNh4hw7kfasQa1W5AzfUmtRVQc5nhGGrsgrFl7bOooTeogW+Bmn8znBNqyJSlW1BzpR96ghpuqHnSDOf1L5P2/hk='
LINES={1:'You have obtained 143 Adena.',2:'Use Antidote.',
       3:'You have obtained 30 Bone Arrow.',9:'You have obtained 148 Adena.'}

def cases():
    for n,kind,lo,hi in json.loads(zlib.decompress(base64.b64decode(DATA))):
        masks=[np.unpackbits(np.frombuffer(bytes.fromhex(x),np.uint8),count=19*345).reshape(19,345).astype(bool) for x in (lo,hi)]
        row=np.zeros((19,345,3),np.uint8)
        row[masks[0]]=(0,170,230) if kind=='shot' else (180,180,0)
        row[masks[1]]=(0,170,250) if kind=='shot' else (195,195,0)
        yield n,kind,LINES[n],row,masks

class Bundle0755ChatTests(unittest.TestCase):
    def test_exact_pairs_recover_correct_events_before_ocr(self):
        seen=set()
        for n,kind,line,row,masks in cases():
            with self.subTest(row=n):
                for t,mask in zip((230,250) if kind=='shot' else (180,195),masks):
                    np.testing.assert_array_equal(colour_mask(row,kind,t),mask)
                self.assertEqual(recognise(row,kind),line)
                with patch('tracker.tahoma_active',return_value=True),patch(
                        'tracker.single_ocr',side_effect=AssertionError('witness invoked OCR')) as ocr:
                    out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(out),1)
                self.assertEqual(out[0][0],'template_line')
                self.assertEqual(parse(out[0][1]),parse(line))
                ocr.assert_not_called()
                seen.add(n)
        self.assertEqual(seen,set(LINES))

    def test_exact_witness_does_not_generalize_to_changed_pixels(self):
        for n,kind,line,row,masks in cases():
            y,x=np.argwhere(masks[1])[0]
            modified=row.copy()
            modified[y,x]=(0,170,230) if kind=='shot' else (180,180,0)
            self.assertIsNone(recognise(modified,kind))
            extra=row.copy();extra[0,30]=row[y,x]
            self.assertIsNone(recognise(extra,kind))
            added=row.copy();added[7,300]=row[y,x]
            self.assertIsNone(recognise(added,kind))
