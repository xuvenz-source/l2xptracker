"""Exact masks from final 0.63.22 evidence: amounts verified visually."""
import base64
import zlib
import unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from small_reward import recognise_small_adena,small_adena_library
from tracker import configured_ocr_rows

FIXTURES=[
  [
    57,
    "eJxjYBiugCOBgQnGdvj5g4UJt1ImBQZGGFvBgYWdEbdSxoVPHDY8UWd4eDSi4IMCC1N7n44FLrWBkxRcONUcTggppZyQY2J08ZmI0w0CrQJKPEDlkoJKLoxNjEIqHs04/eXUIWjk+cEupWO+EoMjw0/hJz4NOJSyKLpwTJRoEFBy8RBkUGRw6WRSccChlElSjcWjJ4FHUEmNo0GxwdHloJAKDqWM7L1Mym5yzMcmCj4+8KFBYZ5NxyVcjh2WAADlgiwV",
    "eJxjYBiugEOBgQnGdvj5g4UJt1ImBQZGGFvBgYWZEbdSRsUjDhueqDM8PBpR8EGBham9T8cCl9rASQounCoOHUJKLh1yTIwuHhNxukGgVUCJBaRcUMmFsYlBSMWjEae/nDoEjTw/2KV0zFdicGT4KfzEpwGHUhZFF46JEg0CSi4eggyKDC6dTCoOOJQySSqxePQ4cAgqqXA0KDYwujQKqeBQysjOy6TsJsd8bKLg4wMPGhRm2XRcwuXYYQkAW48pMg=="
  ],
  [
    48,
    "eJxjYBiugCOBgQnGduB4IMCBWymTAgMjjK3AM0OGBbdSxoVHHD48UWd4eDSi4AOXC5ecxccHuNQGTlJw4VRzOCGklHKC04RV0sgHpxsMWgWUeIDKJQWVXDj6WDwmKvHg9JdTh6CR5we7lI75Suwvm5/4TzTCpZRF0YVjokSDgJKLhyCDiqOQCsdEXEqZJNVYPHoSeASV1DgahBJbhVk8JuBQysjez6TsJsd8fKLg4wMcD5oqPil74DJ2WAIAFGwsAw==",
    "eJxjYBiugEOBgQnGduB4IMCBWymTAgMjjK3A0yHDglsp48IjDhueqDM8PBpR8IHLhUvOYsMDXGoDJym4cKo4dAgppXRwmrAKGrngdINAq4ASD0i5oJILRx+Lx0QlnG7gcOoQNPL8YJfSMV+J/UXzE/+JRriUsii6cEyUaBBQcvEQZFBxFFLhmIhLKZOkEotHjwOHoJIaR4NQIqsQi8cEHEoZ2XmZlN3kmI9NFHx8gONBU8UnZQ9cxg5LAAC3bSk7"
  ],
  [
    47,
    "eJxjYBiugCOBgQnGdpD8wcKEWymTAgMjjK3Aw8LOiFsp48InDhueqDM8PBpR8IGLham9T8cCl9rASQounGoOJ4SUUk5wMjG6+UzE6QaBVgElHqBySUElF44mRiEVj2ac/nLqEDTy/GCX0jFfif0xw0/hJz4NOJSyKLpwTJRoEFBy8RBkUGRw6WRSccChlElSjcWjJ4FHUEmNo0GwwdHloJAKDqWM7L1MysfkmI9PFHx8gKNBYZ5NxyVcjh2WAAC3TCsR",
    "eJxjYBiugEOBgQnGduD8wcKEWymTAgMjjK3Aw8LMiFspo+IRhw1P1BkeHo0o+MDFwtTep2OBS23gJAUXThWHE0JKLh2cTIwuPhNxukGgVUCJBaRcUMmFo4lBSMWjEae/nDoEjTw/2KV0zFdif8jwU/iJTwMOpSyKLhwTJRoElFw8BBkUGVw6mVQccChlklRi8ehx4BBUUuFoEGxgdGkUUsGhlJGdl0nZTY752ETBxwc4GhTm2XRcwuXYYQkAEXgn8Q=="
  ]
]

def rows():
    for value,lo,hi in FIXTURES:
        row=np.zeros((19,345,3),np.uint8)
        for level,bits in ((180,lo),(255,hi)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),count=19*345).reshape(19,345).astype(bool)
            row[mask]=(level,level,0)
        yield value,row

class Adena06322Tests(unittest.TestCase):
    def test_visually_verified_amounts_not_ocr_majority(self):
        for value,row in rows():
            with self.subTest(value=value):
                self.assertEqual(recognise_small_adena(row),(value,))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('exact native amount should bypass OCR')):
                    self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',f'You have earned {value} Adena.')])
                self.assertIsNone(recognise_small_adena(row[:,30:]))
                damaged=row.copy();damaged[-1,100]=(255,255,0)
                self.assertIsNone(recognise_small_adena(damaged))

    def test_48_never_uses_conflicting_digit_label(self):
        _,row=list(rows())[1]
        data={t:{k:set(v) for k,v in small_adena_library(t).items()} for t in (180,195)}
        for library in data.values():
            library.setdefault('d:6',set()).update(library['d:8'])
        with patch('small_reward.small_adena_library',side_effect=lambda t:data[t]):
            self.assertIsNone(recognise_small_adena(row))

    def test_live_native_adena_requires_corroboration_for_2_or_8(self):
        from test_final_evidence_06317 import rows as historical
        from performance_stats import PerformanceStats
        from ocr_evidence import OcrEvidence
        row=dict(historical())[8]  # Verified native candidate: 108
        evidence=OcrEvidence()
        stats=PerformanceStats()
        for reads in (
                ('You have obtained 102 Adena.','You have obtained 102 Adena.'),
                ('You have obtained 108 Adena.','You have obtained 102 Adena.'),
                ('You have obtained 108 Adena.',''),
                ('','')):
            with patch('tracker.performance',stats),patch('tracker.single_ocr',side_effect=reads) as ocr:
                result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True,
                            evidence=evidence,verify_native_adena=True))
            self.assertEqual(len(result),1)
            self.assertEqual(result[0][0],'uncertain:adena')
            self.assertIn('native pixel candidate: You have earned 108 Adena.',result[0][1])
            self.assertEqual(ocr.call_count,2)
        with patch('tracker.single_ocr',return_value='You have obtained 108 Adena.') as ocr:
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True,
                             evidence=evidence,verify_native_adena=True)),
                             [('template_line','You have earned 108 Adena.')])
            self.assertEqual(ocr.call_count,2)
        self.assertEqual(evidence.count(),(4,1))

    def test_live_guard_leaves_unaffected_amounts_native(self):
        row=dict(rows())[57]
        with patch('tracker.single_ocr',side_effect=AssertionError('no additional OCR')):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True,
                             verify_native_adena=True)),[('template_line','You have earned 57 Adena.')])
