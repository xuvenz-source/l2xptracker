"""Verified yellow 28 and 48 Adena versus conflicting OCR, 0.63.21."""
import base64
import zlib
import unittest
from unittest.mock import patch
import numpy as np
from small_reward import recognise_small_adena
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows

FIXTURES=(
(28,"eJxjYBiugCOBgQnGdvjwQIADt1ImBQZGGFuBp0OGBbdSxoVPHD48UWd4eLSi4AOTC5ecxYYHuNQGTlJw4VRzOCGklHKC0YRV0sgFpxsEWgWUeIDKJQWVXBj5WDwmKvHg9JdTh6CR5we7lI75SoydzU/8JxrhUsqi6MIxUaJBQMnFQ5CxxVFIhWMiLqVMkmosnj0JPMJKahyNTYmtxiweE3AoZWTvZ1I+Jsd8fKLg4wM/HjRVfFI+gcvYYQkAM88umg==","eJxjYBiugCOBgQnGdih4IMCBWymTAgMjjK3A0iHDglsp48IjDhueqDM8PBpR8IHJhUvOYsMDXGoDJym4cKo5nBBSSulgNGEVNHLB6QaBVgElHqBySUElF0Y+Fo+JSjw4/eXUIWjk+cEupWO+EmNH8xP/iUa4lLIounBMlGgQUHLxEGRscRRS4ZiISymTpBqLR48Dj6CSGkdjUyKrMIvHBBxKGdl5mZTd5JiPTRR8fODHg6aKT8oeuIwdlgAAJ9ArAw=="),
(48,"eJxjYBiugCOBgQnGdpB4IMCBWymTAgMjjK3A0yHDglsp48InDhueqDM8PBpR8IHLhUvO4sMDXGoDJym4cKo5nBBSSjnBacIqaeSC0w0GrQJKPEDlkoJKLhx9LB4TlXhw+supQ9DK84NdSsd8JfaXzU/8JxrhUsqi6MIxUaJBQMnFQ5BBxVFIhWMiLqVMkmosHj0JPMJKahwNQomswiyeE3AoZWTvZ1I+Jsd8fKLg4wMcD5oqPimfwGXssAQAPRQsZQ==","eJxjYBiugCOBgQnGduB4IMCBWymTAgMjjK3A0yHDglsp48IjDhueqDM8PBpR8IHLhUvOYsMDXGoDJym4cKo5nBBSSungNGAVNHLB6QaBVgElHpByQSUXjj4Gj4lKPDj95dQhaOT5wS6lY74S+4vmJ/4TjXApZVF04Zgo0SCg5OIhyKDiKKTCMRGXUiZJNRaPngQeQSU1jgYhBVYhFo8JOJQysvMyKbvJMR+bKPj4AMeDpopPyh64jB2WAACqMCmk"),
)
def rows():
    for value,lo,hi in FIXTURES:
        row=np.zeros((19,345,3),np.uint8)
        for t,bits in ((180,lo),(195,hi)):
            m=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),count=19*345).reshape(19,345).astype(bool)
            row[m]=(t,t,0)
        yield value,row

class Adena06321Tests(unittest.TestCase):
    def test_exact_native_amounts(self):
        for value,row in rows():
            self.assertEqual(recognise_small_adena(row),(value,))
            # Saturated pixels represent a valid capture at the configured
            # colour; keep lower-only foreground and exact threshold masks.
            row[row[:,:,0]==195]=(255,255,0)
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('native Adena')):
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',f'You have earned {value} Adena.')])
            self.assertIsNone(recognise_small_adena(row[:,30:]))
            damaged=row.copy();damaged[-1,100]=(255,255,0)
            self.assertIsNone(recognise_small_adena(damaged))
