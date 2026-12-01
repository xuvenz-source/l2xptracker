"""Historical native XP replay and digit reuse across fully padded rows."""
import base64
import unittest
import zlib
from unittest.mock import patch

import numpy as np
from chat_native import colour_mask
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows
from xp_exact17 import digits, number, recognise_padded


# Original foreground masks; historical v0.63.3 and v0.63.6 captures.
# No resized text, OCR-generated glyphs, or background pixels.
FIXTURES=(
((382,19),
"eNrdkrFKA0EQhv/ZW7whhmNzWEmKdbkHiJDCSibHEi6deQQ7y1jabSSQOxDk8gjqg9jZ+gjnG/gIngg2q0XAyqlmhm+G+fkH+McRAPuVMVSyHSP7bMrzuItQZUHfhVHeOAH0ASkdr1VDf5iVk2x4ky+3QdnwYK8vO7MxLmYvcusZwqh2Sies0xGqNTZ2bSKUeKnswqFyvu3PWYkJytf6hOp4LZf1KJ+957O8uG9RCL1gV4i9olXMlkfSGKac20JqchhYbl0vdvCDMnK6ugMH31gtPdPA97MaRiLWTF7dFN309HGRHifpOZie5uEtnN3+bgjtYR7vwcofPs0HU6QryA==",
"eNrdkkFKA0EQRX9XmqGIYeg0riSLtpkDjJCFbqQMTZzszA1cutQbdDTgDAgyOYJ6kBzBI8QbeARHBDeti0BWqVVV8epTxS9gjyMC7idjUO9xhPy7KevRJkHJQf0WhoLxAuhMkf5DdxAOcinzwZmdP0Ry8cXdXW/M0vgUvbIuMIRRrUgTaxqiWmDpFiZBFc/JzRwqH9punVJMpFDrY1Wnsjyph1Z92gtbPLcoRF1iVYi7wW3KTg6lMawst4XUyqPvuPXdsf0UJeV19QSOoXFaOqZB6GY1jCSsKd/9GOvxyessO+pl52D1No0f8fT+f0PUFubxFqzs8Gm+AEtbKlQ="),
((170,7),
"eNrVkrFKxEAQhv9d19wk1SaFxXHo3LKFpYW1zMlyBDsf4TrtTnyBTSN7lcZH8Eli52OIvoBYWRqQqxJEK3Gqn+FjmPn/Af5ZWcB8KQXI/KPDM0AH8ToO2QDwVusdiPa9EEN2ZK5KzeppqR5v3dnRG5lQuMnePkTSEC10oAakkFciURxfWZOs1kaG7LzgkHvkpr7noHWpCL6OnPHIBnSunZzo2oX2na1Ns3XugsJuN2TpNJVOwS0qn0o0Rh6wqdjicOQy8bIpo7LUeqTeO7ozddv3F0NUZ1OzjLPs5viSX2UdO8RpuCC80DeJ8M/DU78Imv7owT4BE1YqwQ==",
"eNrVkjFKxUAQhv9dhzhJIZsgIq9xs2xhaWEt82SRYOcR7LR74AU2jeyrNB7Bk0RsPIZ4ArGyNCBWG0Qrcaqf4ZthZv4B/lkYgD6VAqR9H/EM8F68ijkbAPul9QZE+0kIsZnpq1J//lSohxt3evDKFCq3ubMFkZSjFQL3YIWyEYnibGsoGa1JcratbCg9SurubNC6VgzfRVvYmQn4TDs50p0Lw5s1SNur0k0rqDFn+TjVTsEtG59q9CT3WDdTzf7MZkKyrqMyPHik6XZ8S90w5Zc5qosFncTd4vrw0j7KKo6Ii3DBeOFvHLE/N0/9wmj+owf7AGwJKb4="),
((584,31),
"eNrdkjFKBEEQRX83jVOsy9DTGMkGRdMHGGEDw3ZoZDbbPYF4g9XMrMfEGViQ2SOoB3GjTT3CHMEjOCKYtAYLRlYlVcXj8+EX8I8rAvw1EWS2l8g/j0OcDQkqGeJ70RxK6wGFjVQ/6E7DcV6V+fTOrB4aaeMT31wPYG1TdGk4EDyh3kqVk8sK1A12aHSCClpJXjBqG/rRzi3rKEMLEm0qS1VbGPFuLox77OGumj22zpMX65StTnynSRjqnW+FpQlTb1FhkqJSWFVvQDF0rHwB3yF0GmP7hNXlm51jmJ89L45Os0yORl8u4+71/P73QMQB4dEBrP/Dp/kA+v4tUA==",
"eNrdkjFKxFAQhv83hOywLuFtsBKL4ZEDRNlCuzE8NNu5J9Aj6A1etElgQbJHUA+yVrYeIUfwCEYEm6fFgpUzzczw8fPDP8A/rgDI18SgySsh+zwO4XCIUBKY78WKL50CCdaU/KA783uZltnsNF/dN+TCo9xeDxDrYvSSxDOUUW8oyVCkc9QNxrYRanhFshTUzvejnWOxgXwLNm0sy1U7z817fpYXDz2Kq+YCm0JZcROz1b52lk3OfaGtcTwV7h0qTGOU4JJ6DQ6+k0QNtIPvLMbWiLXlm1tguzh6WqYHk5RGo8/n4WV7cvd7IGaH8HgHVv/waT4AuForvQ=="),
)


def rows():
    for expected,lo,hi in FIXTURES:
        row=np.zeros((18,349,3),np.uint8)
        masks=[]
        for t,bits in ((235,lo),(245,hi)):
            m=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),
                             count=18*349).reshape(18,349).astype(bool)
            masks.append(m)
            row[m]=(t,0,t)
        assert not (masks[1] & ~masks[0]).any()
        yield expected,row


class HistoricalXPTests(unittest.TestCase):
    def test_original_native_rows_and_pipeline(self):
        for expected,row in rows():
            with self.subTest(expected=expected):
                self.assertEqual(recognise_padded(row),expected)
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.recognise_small_reward',return_value=None),patch('tracker.single_ocr',side_effect=AssertionError('OCR unnecessary')):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(result,[('template_line',f'You have acquired {expected[0]} XP and {expected[1]} SP.')])

    def test_complete_body_padding_and_clipping(self):
        for expected,row in rows():
            ys=np.flatnonzero(colour_mask(row,'xp',235).any(1))
            body=row[ys[0]:ys[-1]+1]
            for h in (14,16,18,24,40):
                padded=np.pad(body,((1,h-13),(5,7),(0,0)))
                self.assertEqual(recognise_padded(padded),expected)
            self.assertIsNone(recognise_padded(np.pad(body,((1,0),(0,0),(0,0)))))
            self.assertIsNone(recognise_padded(row[:,26:]))
            self.assertIsNone(recognise_padded(np.zeros_like(row)))

    def test_all_ten_digits_and_recombined_numbers(self):
        for t in (235,245):
            table=digits(t)
            shapes={}
            for (shape,bits),labels in sorted(table.items()):
                if len(labels)!=1:continue
                d=next(iter(labels))
                h,w=map(int,shape.split('x'))
                m=np.unpackbits(np.frombuffer(bits.to_bytes((h*w+7)//8,'big'),np.uint8),
                                count=h*w).reshape(h,w).astype(bool)
                if m[:,0].any() and m[:,-1].any() and m[0].any() and m[-1].any():
                    shapes.setdefault(d,m)
            self.assertEqual(set(shapes),set('0123456789'))
            def numeric(text):
                chunks=[]
                for d in text:
                    if chunks:chunks.append(np.zeros((9,4),bool))
                    chunks.append(shapes[d])
                return number(np.concatenate(chunks,axis=1),table)
            for text in ('0','9876543','120','603','1111','4056789'):
                self.assertEqual(numeric(text),int(text))
            self.assertIsNone(numeric('01'))
            self.assertIsNone(numeric('12345678'))

    def test_dual_threshold_disagreement_never_authorized(self):
        _,row=next(rows())
        with patch('xp_exact17.read_mask',side_effect=[((382,19),4,[(1,2)]),((282,19),4,[(1,2)])]):
            self.assertIsNone(recognise_padded(row))
        with patch('xp_exact17.read_mask',side_effect=[((382,19),4,[(1,2)]),((382,19),5,[(1,2)])]):
            self.assertIsNone(recognise_padded(row))
