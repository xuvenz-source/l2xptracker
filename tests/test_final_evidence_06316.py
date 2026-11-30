"""Native v0.63.16 reward masks, including complete edge-touching XP rows."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from small_reward import recognise,recognise_xp16
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS

DATA='eNrtWVt2ozAM3Uu/+ZBkBeS15PQj48D+lzBXhjSkQ1uHSWdOW3FOH9iW/LgPRHI8csdDdzweOkkdSydk3ZORX0I3l9WmZIlG/DfMjYomJRoHUt2IWZqUjElELzE9lTmOEqOjpExWPDWPqll7xgxqysSKtCMGzOPxo2KUPZmH19QkiCGuNzWmIIZlGV9jmOwwx2RfoJp4TG0hM/XfyMPeOq+rIMMSI2ppxBxLzOQxlHx4wRnkawwPLzG1CfOu56kX+9JW87DPM+9Htfelaf030xJjVM9tHUOKM0t0RocvY8RiEp8SYgY+0VB6nuoh07kOGDACR8KbwNx9fU7M03P33wlIawLSawLyDQH5fQLagwlIbQSk3QTkvyFguRKw/7oEfAYFZY8VyoOYaF/BCims8MdbYfrWVpjDCt0K08+tCjmqwrDCqAqjKlysUP9nVfhVX5CHsMKoCsMKv5kVHuKzwrDCsMIHVoX0r6xQwwofaoV9VIX3MpHjBTmqwqgKv50VDmGFYYVhhVEVhhVavCDHN8hhhYsVUnxt8nOtMEdVGJ8VhhXGN8hhhUwd28UL4Yt9BhP72ww2Q+5NTJNvbSbm5byu23zZMQ7LqGQDh2YC8slpRr/w3BVAOKXzODBIaIM5X9CFAckm2OCBs7NGgXOvSILzBJ7Jb7AA3GFA8gioYqFYqRFiJ+rVMte3WMZCdbkr4JqYMbJonkhYfRLVKftW2DL8rt4lT+OEQRwbWE8nxDnhwFlsDzSvtPB+pMEKMUe2ghPzhWpBisonNukZq/O7jLGDTc6d4j6fypTyqFZ3iw4bccT46/12NYYWNIZ2NDDfGo2yRkO20UB/Cxo8o8GPQsN2o+ELtQUNJNQbNGhGw8cOi5IrGoAhn95Go6qE71SJNOMykLWqxJpx0WaVyCYupy1cqFUl9J5KzmmFC9I0q4T2q2Q/GmuVjHI/GvoHGnw/GpsqIduNxlsqQRqczRsqKbcqoS2VyOc9S9TufpZ8qJK+GRe2VlyQvhUX2VKJbTxLKL1yr/0qkYc9S+gFDXlPJdKskhmNueaydfG4oCGbaOgHaNhuNBaV6FUlckGjqkQaniUrNHRWyfNv96kwTQ=='

# Preserve the original 215+ yellow classification pixels separately.
# The 180/195 masks alone cannot reconstruct the configured colour gate.
CLASSIFICATION='eNq1k0tuxCAQRO/itRdVDTZNrhJl4XjwJaLcPdV2JppPEjGRwgLRH4qCJ94GYnh6nkZLYx0513Fwg8Y+7SPifKSIgqYZvldsb+JXZz4vieTI7liPnaBxzRmvaNkK0OzUCm1NXtQHU2lhS646JlK6ytRIe2VGrkopkIGEoyFKhE8ME7nGZL5IyaNXBigpfEbqVdXJZLluMOaJob7VuIpkPLU9SiHD41jKPrFon9SVkVF6zvvhUZfMYdR91SXXEAyjYd3o8TbTHkVvwUlGk0pNT7OxLtq2cUHxzZueePYt6o7hZRzIWyT4BYl1IynoRuLdSHKKU3qQ2D8gQTcSyXyPhPdIcI/EHkHy51+CSyTzA78El0jmbiToRhJGO5HYz0j8Gol1/JJyhaSckbx/AG2IAZA='

def rows():
    classification=json.loads(zlib.decompress(base64.b64decode(CLASSIFICATION)))
    for i,height,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        kind='xp' if i<=9 else 'adena'
        row=np.zeros((height,345,3),np.uint8)
        for (y,x,h,w,bits),t in zip(masks,(235,245) if kind=='xp' else (180,195)):
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][m]=(t,0,t) if kind=='xp' else (t,t,0)
        if kind=='adena':
            y,x,h,w,bits=classification[str(i)]
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][m]=(215,215,0)
        yield i,kind,row

class FinalEvidence06316Tests(unittest.TestCase):
    def test_native_rewards_without_ocr(self):
        for i,kind,row in rows():
            expected=(292,11) if kind=='xp' else ({10:128,11:118,12:138}[i],)
            with self.subTest(i=i):
                self.assertEqual(recognise(row,kind),expected)
                with patch('tracker.single_ocr',side_effect=AssertionError('native verification should bypass OCR')):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                self.assertEqual(parse(result[0][1]),('xp','You','XP / SP',292,11) if kind=='xp' else ('adena','You','Adena',expected[0],0))

    def test_edge_exception_only_complete_verified_pair(self):
        for i,kind,row in rows():
            if kind!='xp':continue
            with self.subTest(i=i):
                self.assertEqual(recognise_xp16(row),(292,11))
                self.assertEqual(recognise_xp16(np.pad(row,((0,1),(0,0),(0,0)))),(292,11))
                self.assertIsNone(recognise(row[:-1],'xp'))
                self.assertIsNone(recognise(row[:,24:],'xp'))
                extra=row.copy();extra[-1,140]=(245,0,245)
                self.assertIsNone(recognise(extra,'xp'))
                changed=row.copy();changed[:,132:137]=0
                self.assertIsNone(recognise_xp16(changed))
