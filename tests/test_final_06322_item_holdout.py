"""Separate final 0.63.22 captures; no item masks harvested into training.

These three representative rows test false acceptance and report coverage,
not independent general accuracy. Known items may safely abstain.
"""
import base64
import zlib
import unittest
from unittest.mock import patch
import numpy as np
from shared_item import item_candidate,strict_item_candidate
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows,parse

FIXTURES=[
  [
    1,
    "adena",
    "You",
    "Orc's Necklace",
    "eJxjYBiugCOBgQnGdrBhEGA4wsAigF0pkwIDI4ytoMjAwZDEwMSBXSnjwicOG56oMzw8GlHwQeHKlwJNGVuVgs8N2NQGTlJw4VRzOCGklHJCQOOQg8hMg00shxWwKRVoFVDiASqXFFRy4RBxUOD0mFDI5ojVuRxOHYJGnh/sUjrmK7FwKfCxLD9hMVPhBzalLIouHBMlGgSUXDwEmXgFGJqMWEQ8JjhgDQJJNRbPngQeQSU1joaWHgZHyWZOFR8DbGoZ2XuZlI/JMR+fKPj4gI3z4QM9FV8uLj6P1V/DEgAAksQ29w==",
    "eJxjYBiugCOBgQnGdrBhEGA4wsAigF0pkwIDI4ytoMjAwZDEwMSBXSmj4hGHDU/UGR4ejSj4oBDypEBTxlKl4HEDNrWBkxRcONUcTggppXQIaBxyEJlosIjlsAI2pQKtAkosQOWSgkouHCIOCpweEwqZHLE6l8OpQ9DI84NdSsd8JRYuBT6W5ScsZir8wKaURdGFY6JEg4CSi4cgE6sAQ5MRi4jHBAesQSCpxOLRk8AjqKTG0dDSw+Ao2cyp4qOATS0jOy+Tspsc87GJgo8P2Dg3H+ip+BK4uB+rv4YlAABQmDMx",
    [
      "You haye earned Cre's Necklace,",
      "You heave earned Ore's Necklace,",
      "You have earned Cre's Hecklace,"
    ]
  ],
  [
    4,
    "adena",
    "You",
    "Werewolf's Fang",
    "eJxjYBiugCOBgQnGduRoAJIsGQw1WJUyKTAwwtgKLg4gERcGBaxKGRcecdjwRJ3h4dGIgg+qyl1FSoVVFgIWGz5gURs4ScGFU83hhJBSSofQZJWUSSkTFTiYXE5gUWrQKqDEA1QuKajkwukppBSq6CHAfljJBZu/nDoEjTw/2KV0zFdi0vgprzVhCTsTz0QlLEpZFF04Jko0CCi5eAgytjh0iHoEMTiyeEzEFgSSaiwePQk8gkpqHA3HDNxY3DwZFJpUPCZgCQL2XiZlNznmYxMFHx9I5ld8pHik8YHDJWVs/sIBFIhXakC80gLilVIEAJ3/OJk=",
    "eJxjYBiugEOBgQnGduQAkSwZDDVYlTIpMDDC2AouDiARFwYFrEoZFY84bHiizvDwaETBBxXlriKlwioLAYsNH7CoDZyk4MKp4tAhpJTSITRJxWVSykQFDiaXDixKBVoFlFhAygWVXDgdhZRCFT0E2A8quWDzl1OHoJHnB7uUjvlKTBo/5bUmLGFn4pmohEUpi6ILx0SJBgElFw9BxhaHDkGPIAZHFo+J2IJAUonFo8eBQ1BJhaPhmIIbi5sng0KTiscELEHAzsuk7CbHfGyi4OMDSfyKjxSPND5wuKR8AmuAYQUKxCsVIF5pAfFKKQIAc3Q1lA==",
    [
      "YOu have earned Wiearewolf's Fang.",
      "YOU have earned Werewolt's Fang,",
      "YOu have earned Vearevyolf's Fang."
    ]
  ],
  [
    5,
    "item",
    "Hegel",
    "Broadsword Blade",
    "eJxjYBiugEWBgUHBAchoYnBgYGJvAPKAHAEbB0YMpUwCQAmQrCMQMzIBWUABBg5BBYYGdKWMHIkPO8RkLNh0nwsdbG8U6rGoeNFw1IZj4uHDGMa2cAqocDQqMExw8BRQcWhkZHJpcBBiYuEQAjsLBdS5dAqxOExg0Vig0imkUNHhqOTI0irIfIRTSAFdqaKdy08mJXcmkYBJLj8FFF1UJsqscupoZFLp/ICuVGCCkkOjkIIjl0ankkOHwCIRj0YXRReHViUXDH9xOAgyOHQKKHCyuExUcOEIEFJxmMiopOAwUckBXS2L4rF2BZeMBxIPZ3m0S7F3GFxc3NEscMHGrZcPw18MDFiEqAAe0MRUIgEApVg91w==",
    "eJzdULFKA0EQnRsXs4rF3BFE5Iq95Yo0gmWKIHOyaOz8BEs/IZXcqjn3QCFnaSXa+RVKtNc/SCpb23SudmYtLLTxwcDMe4/HzAD8VwgFoNg3x8CArdJPfqAeR4EVyQsfauErQt95AmSsoJy3RvJg6lbT7uLGa/JwZpPz7mBSPqWyGY+D2FNJubQKiPdIsQUUJSMKSZ9rfcER1yh4JDrXeY1q4ApdiGG88LiUBKnZlpmh3sX2/qWZkTJ5k95tO4t5/TZvpZFmm6hiuVNrdnTT7lvIDA+1Ce6SHAPXpCJhGjCSkpybSCtudPADkVWVMoeTtelVv1pvuc2XW3dCz72di5XgLoBvqF/A/Z+k/hDvAEw7QQ==",
    [
      "Hegel has obtained Broadsword Blade.",
      "Hegel has obtained Broadsweord Blade,",
      "Hegel has obtained Broadsword Blade."
    ]
  ]
]

class HeldOutItemTests(unittest.TestCase):
    def test_new_captures_no_wrong_item_or_recipient(self):
        native=0
        strict=0
        reviewed=0
        for index,kind,who,name,lo,hi,reads in FIXTURES:
            with self.subTest(row=index):
                row=np.zeros((19,345,3),np.uint8)
                for threshold,bits in ((180 if kind=='adena' else 230,lo),(255,hi)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),count=19*345).reshape(19,345).astype(bool)
                    row[mask]=(threshold,threshold,0) if kind=='adena' else (0,threshold,0)
                expected=('item',who,name,1,0)
                candidate=item_candidate(row,kind)
                if candidate is not None:
                    native+=1
                    self.assertEqual(parse(candidate[0]),expected)
                    if strict_item_candidate(row,kind,candidate):
                        strict+=1
                        self.assertEqual(who,'You')
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads) as ocr:
                    output=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(output),1)
                typ,text=output[0]
                if typ.startswith('uncertain'):
                    reviewed+=1
                    if candidate is not None:
                        self.assertIn('native pixel candidate: '+candidate[0],text)
                else:
                    self.assertEqual(parse(text),expected)
                    self.assertEqual(typ,'line') if who!='You' else None
                self.assertGreaterEqual(ocr.call_count,2)
        print(f'Final 0.63.22 held-out item replay: native {native}/3; strict {strict}/3; reviewed {reviewed}/3')
