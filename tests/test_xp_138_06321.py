"""Verified native 138 XP evidence, 0.63.21, fully padded 19px rows."""
import base64
import zlib
import unittest
from unittest.mock import patch
import numpy as np
from xp_exact17 import recognise_padded
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows

FIXTURES=(
(5,"eJzdkL9KA0EQxr/dG8wiGva2kBBE1836BhaWk7jFpcsjWFpqZ7knCHcgaO4JxCew9AECeY0rBFsfwSskzZ6gYJWvmj+/mWE+YFulAPkdRlh93XLbFY/xkaLSQmwSPaLKMUBKyBQFVvz6PkG7Xp6Obglh1w0OjgilTsmFsUGBFYpGktzRgxxFmUWuUlTfa0cN6M7PcycwFAq+iNjjnr9mVW6mn2Zq/OMSsSjXaHx35C1F6SSoDsltbYKK7PkFtbGERY8FwlHxABVDbYmtRI1Qa4KyCSqyfTnhYXYxPnu6eT6/bBHH4epQrHos2Mz83EoUf4/yH9b+n74AbEUtEQ==","eJzdkD1KBEEQhV/3FNrIuvR0IMsi2LbjDQwmLLWDNtsjaGboEXoEYRoE3TmBeAKPYLCw15hAMPUITiCb9AgKRr6ofr6q4hXwX6UA+RVGWH3Tox+KB3jPUWkhNomeUesYICVkjgIrfnkr0K+Xx7Oa4Hfc9t6U0OicXEjrFVghdJIk6a0SoSkitzmq77SjDnRbXWgnMBUKVYiY8Iivs7Y04sOcmuphiRiaNbpqOFLnKB16NSClTcaryBU/IxlLWIy8AI7CPVT0yRJbiQSfBk/KZqgoduURT4rz+cnj1VN9+Yo499f7YjXygs3M961M8eco/2Lt3+kTj9ErVg=="),
(4,"eJzd0LFKBDEQBuB/csHLiR7ZFCJXyLgX38DiyjlNsXb3CJaW2llmBWEXBN19AvEJLH2Ag3uNLQRbH8DCK+SarKBg5V9Nki8DM8B/jQHUVxnB9rKTbn1J9JZSxaDNwc50lQugqVQpBS/l+XWKbtUc7V9rhO18uHdAUtqULhyHEcToolVBbdlhhqIhliql9tbmumV948+ynDCmEXxR2h3pmeukytz83c2dv28Qi3KF1ssHXlKqD4NZk4xrF0wUL0+oHWsselZAuS7uYGKoWQsrrhFqq2A4oTTYVVMZD04nxw9Xj7PzDnESLoiWPSvY/Pn+KUn8OZVftP27fALDES8G","eJzd0DFKRDEQBuB/ssENokteClm2kJiNN7CwHDXFs9sjWFpqZ5kIwgsIuu8E4gksPcDCXuMVgq0HsHCLZZs8QcHKv5okXwZmgP8aBYh1GWH1VYdudUl4L6mwoM1Bj2XjGJCUREmBBb+8TdEt54fjG4mw7YZ7+8RJl3JmbFBghboVUmzpYYU6keWmpPpOO9lC3vpz7QgjUvB10jvcM9dpUxn6MCfGP8wR67RE6/kTryWVB0GtSGWzCSqy52dkYyVmPSsgJ+t7qBiylWwFMkLWAsoWlAa7Ysqjwdnk6PH66fiiQ5yES6JFzwo2f75/KhJ/TvkXbf8uX1a+La4="),
(4,"eJzdkD9KA0EUxr83GcwoGmanEEkhz8l6A4uUL2aKtcsRLC21s5wVhF0QzO4JxBNYeoBArrGFYOsBLLSQNLOCgpVf9f783gfvA/6rDKC+ygi2l510n0Oi1xRVDNo0dqorL4CmUqUoeCVPLxN06+b44Foj7Pjh/iFJaVN04ThsQ4wuWqXVlh1mKEpiqVLU3lqvW9Y3+VnmCSMyyIvS7krPX6dV5mZvbuby+waxKNdoc3nHc4rqo2AaGzOuXTBRcnlE7Vhj0RMBeV3cwSxDzVrYc41QWwXDCUqDPTWR0WA+PllePUzPO8RxuCBa9USwufl+lSj+HJVf2P6dPgB9NS71","eJzd0LFKBDEQBuB/cgMXRI9sCjmukJhb38DCck5TrN09gqWldpaJIOyCoLdPID6BpaXFwb3GFoKtD2DhFXJNVlCw8q8myZeBGeC/RgPqq4xw5qJDt74kvOVUOdDmYMZcewGYksopsJSn1ym61eJgfMUIW364u0eSTC7n1gUN0ahaxYrNsECVyEmdU3NjPLfg6/LUeMKINMoqmW3pmeu4Luzs3c5sebdArNIKbSkfeM4p7we9JoVrbNBRSnlEYx1j3rMC8lzdQsfQOBan0CA0RkG7jNJgR01lNDiZHN5fPhydvSBOwjnRsmcFmz/fP2WJP6fyi7Z/l0+USi3M"),
(4,"eJzd0DFKRDEQBuB/ssENokteClm2kJiNN7CwnNUUsdsjWFpqZ5knCC8g6L4TiCew9AALe41XCLYewMItZJs8QcHKv5okXwZmgP8aBYivMsHqyw7d+pLwVlJhQZuDHsvGMSCpFiUFlvz8OkW3WhyOryXCthvu7RPXupRzY4MCK8RWSLGlhxViTZabkupb7WQLeePPKkcYkYKPtd7hnrlOmsrM3s3M+PsFUqxXaD1/4KWk8iCoNalsNkEl9vyEbKzEvGcF5GS8g0ohW8lWICNkLaBsQWmwK6Y8GpxOjh6uHo/PO6RJuCBa9qxg8+f7pyLp55R/0fbv8gm3oC3v","eJzd0DFKBDEUBuD/ZR4aZF0yKWTZKo7jDSymfGpgY7dH2O0sPUJGEGZA0J0TiCfwCBYLXmMKwdYDWLiFbJMRFKz8q5fky4P3gP8aDaivMsKZqx795pLwllLlQNuDmXBTCMBUq5QCa3l6zdC/rI4nFcPvFbsHY5LapHKunNcQjdApVmx2coSanDQpNTem4A58XV6YgjAmjTLUZiQDc501uaV3e2rLuxViqGfoSvlAlVI+9HpDctdar6OU8ojWOsZ8YAVUcLiFjr51LE6hhW+NgnYJpWxfHckoO5+e3C8fqsUz4tRfEq0HVrD98/1TkvhzKr9o+3f5BLpvK/k="),
)

def rows():
    for sp,lo,hi in FIXTURES:
        row=np.zeros((19,345,3),np.uint8)
        for threshold,bits in ((235,lo),(245,hi)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),count=19*345).reshape(19,345).astype(bool)
            row[mask]=(threshold,0,threshold)
        yield sp,row

class XP138EvidenceTests(unittest.TestCase):
    def test_four_original_partial_rows(self):
        for sp,row in rows():
            with self.subTest(sp=sp):
                self.assertEqual(recognise_padded(row),(138,sp))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.recognise_small_reward',return_value=None),patch('tracker.single_ocr',side_effect=AssertionError('native XP')):
                    self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',f'You have acquired 138 XP and {sp} SP.')])

    def test_clipping_and_unexpected_edge_rejected(self):
        for sp,row in rows():
            self.assertIsNone(recognise_padded(row[:,30:]))
            damaged=row.copy();damaged[0,100]=(255,0,255)
            self.assertIsNone(recognise_padded(damaged))
            damaged=row.copy();damaged[:,140:144]=0
            self.assertIsNone(recognise_padded(damaged))
