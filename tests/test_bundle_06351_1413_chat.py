"""Final 0.63.51 14:13 UTC training evidence, complete visually verified rows."""
import base64,zlib,hashlib,unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from chat_native import colour_mask
from verified_rewards_06330 import recognise
from tracker import configured_ocr_rows,parse

META=[
("item",19,"You have obtained Charcoal."),
("item",19,"You have obtained Blue Diamond Necklace Gem."),
("item",19,"You have obtained Blue Diamond Necklace Gem."),
("shot",19,"Use Soulshot: D Grade."),
("adena",19,"You have obtained 181 Adena."),
("adena",19,"You have obtained 148 Adena."),
("adena",19,"You have obtained 219 Adena."),
("item",19,"You have obtained Blue Diamond Necklace Gem."),
("item",19,"You have obtained Charcoal."),
]
DATA='eNrt2z1v20YYB/DnTifpJLDqiTEMuxDUE00kSwfX8KAhA6kyAT0l3lqggxN0sLfEXVSgAym/SYHtmEaXFGmbGPkA+QgyYBTu1HyCQg08dHTdpd16lF8i2SRFG0qKMneDXuwDYRH38/+50x1AUhsFwN1nTgB4yRAvUUhXzI9/RZh4YIz7r53grojvGS8PJuD+bw8/Gauz0dLsavfSQe2uyq0cGDlCPEwodTm4PKQrW2Ea2ea1R9j2NEIMj/CtsM9VaxZV87ByK6ff8TDW7IZqh3QlFYt6zGE7zW2dukjVzbwedguQRux1A7asGUYMo6VCTg35XCj1AZ4wCmhz/EXz4bOStZAZW+AgmzTjhF3XN5M6NlMdYAZzi4KB3phB0WbAN7MVxwyKbwYuYQZ6zKBoM0rXzD1pJrlm6g5kl7tvxxxoiOdyqBnNAMy6bxUDTP8nvZfty5mi/hlCpS+WRsvpypK+qUyy1OjcWdfZnpyxqMqNhqtx28NbfMRwCAW7GZwz2ZbKTcNTR2w3p1Jua2RRt/rNzJyaGWkd8h27ldeN7/7JFPWPce5IC8mZvOUwVbdWVH7baLRUiohbDMkZVwM6o2qkxSa4qYs/swbNrT4z1mnO1DcK2eWFomLNszXl0fRkp1ywbDn6kmWGHZspXNFMX86cmSmQADP9OXNihrrCDAs2c5IzwgycmsHCDCeLxArJGTLQDFw0UwswA8c5w86bARRo5ixn6hvKqZlV30y7oEgzCc2ZwnBzJtCM2jWT6zNju8PIGXPoZvpqs14zpt4KMiNzRuaMzJmLOQMyZ96vRgSEDjAKPNVOOecG/rkJMPPNUAIMiQdfW2hD9HfHua8v7v4ohj1+enMyou+yw8Vk2mQ6NzFCmER0rZmg1Fq8lQfulhwvakpdKf0Nz61NawXYl42a/VNEV+YacHfH2Kk5FExNtyP/wzgEPD6La4QzT+UR9wAtraHdVW9/dTzVzjbnXx3IsZYgM/B2zQB+WhpkBgkzZOhmKtb68M2AbwbimMn4Zpq+mRSdf7Unx1piarO53tqMPXBY6Djor82qt9ql0PGNnh+I2uwGHInarFonGs+Xqy87wX1nt7mVu278Mk28qa/wRyw9PmXR8LVmxZ/PZMR8BmUpEU9K+FrzlL9uNi5qM1i2Ugd3vKmIteaxk9rMqWlI1UWtFnwLxq+L2mxO2bZmrhGj8ilKXyMzwcvdKPsYT/xcTv0qarM/O/Wv24360cS+HHBJMMOvbkaJMLPXNfP6EmZGhBkLj7F0cbAZfGwG3r2Z7lqzb0YVZoogzNhhZsR85nY59bjXjJzCJDBnaCe2GaVZimsmb8XOmdx0HDPdnKGbsXNm7Y+luGYM3YybM1y9N9jMSc7QjjSTzHWzy5mJyJnKJc3o3ZzRLJybTBe1KDNna83CjJ8z5N2a6c0ZrvK0Gitnnkkzic2ZKj+kJJ4Z/GC/gAfNZ/7qmkG0lv6w9PmDEDPf9+QMLFfw+pMwCJO9OQMN1tBtLxPHzG529+jG/g9xzLQdaAkIToycaRu80Wro+yFmNnrmM98edsyb3xTl4lny5jNV3olvppkZaOZ1HDM9tZnlm2mGhkfffEaYceKacbtmngzBjHbRjB2jNjsx80IOuMTVZm97vxkJ22/G/+f7AHjId5pyH8B7ZEbuA5D7AGSLY2ZoZwEueX6G/ufnZ656FkCen5FmQJ6fiTLTlzPy/ExU+xdxnlld'
COLOURS={'adena':((194,194,0),(255,255,0)),
         'item':((0,249,0),(0,255,0)),
         'xp':((244,0,244),(255,0,255)),
         'shot':((0,170,249),(0,170,255))}

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if hashlib.sha256(raw).hexdigest()!='29c0edd9b9468b54341328c6ff229ac1b5aa3ff012c095e674529691fabfc612':
        raise ValueError('1413 chat mask integrity')
    offset=0
    for kind,h,line in META:
        size=(h*345+7)//8
        lo,hi=(np.unpackbits(np.frombuffer(raw[offset+i*size:offset+(i+1)*size],np.uint8),count=h*345).reshape(h,345).astype(bool) for i in (0,1))
        offset+=2*size
        if np.any(hi&~lo):raise ValueError('Threshold nesting')
        row=np.zeros((h,345,3),np.uint8)
        row[lo]=COLOURS[kind][0];row[hi]=COLOURS[kind][1]
        yield kind,line,row,lo,hi
    if offset!=len(raw):raise ValueError('Trailing foreground bytes')

class Bundle1413ChatTests(unittest.TestCase):
    def test_disputed_foregrounds_recover_verified_events_without_ocr(self):
        for kind,line,row,lo,hi in cases():
            with self.subTest(line=line):
                self.assertEqual(recognise(row,kind),line)
                with patch('tracker.tahoma_active',return_value=True),patch(
                        'tracker.single_ocr',side_effect=AssertionError('Unexpected OCR')) as ocr:
                    out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(out),1)
                self.assertEqual(out[0][0],'template_line')
                self.assertEqual(parse(out[0][1]),parse(line))
                ocr.assert_not_called()

    def test_altered_threshold_and_extra_ink_never_use_exact_witness(self):
        for kind,line,row,lo,hi in cases():
            y,x=np.argwhere(hi)[0]
            changed=row.copy();changed[y,x]=COLOURS[kind][0]
            self.assertIsNone(recognise(changed,kind))
            extra=row.copy();extra[0,20]=COLOURS[kind][1]
            self.assertIsNone(recognise(extra,kind))
