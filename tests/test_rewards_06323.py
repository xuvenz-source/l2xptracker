"""Real 0.63.23 reward masks: seven disputed amounts and one partial XP."""
import base64
import zlib
import unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from small_reward import recognise_small_adena
from xp_exact17 import recognise_padded
from tracker import configured_ocr_rows

ADENA=[
  [
    86,
    "eNpjYBiugEOBgQnGdih4IMCBWymTAgMjjK3g0iDDglsp48IjDhueqDM8PBpR8EGpgUvOYsMDXGoDJym4cKo5nBBSSumQqGEVNHLB6QaBVgElHqBySUElF3ZlFo+JSjw4/eXUIWjk+cEupWO+EktA8xP/iUa4lLIounBMlGgQUHLxEGTScBRS4ZiIMwgklVg8ehJ4BJXUOBrFHFiFWTwm4AoCdl4mZTc55mMTBR8fKDzQVPFJ2YNhJAEAtGoqKQ==",
    "eNpjYBiugIOBgQnGdih4IMCBWymTAgMjjK3g0sDDglspo+IRhw1P1BkeHo0o+KDUwCVnseEBLrWBQgounCoOHUJKLh0SNSyCSi443SDQKqDEMgmoHKiIXZnBY6ISTjdwOHUIGnl+sEvpmK/EEtD8xH+iES6lLIouHBMlGgSUXDwEmTQchVQ4JuIMAkklFo8eBw5BJRWORiEHViEWjwm4goCdl0nZTY752ETBxw4FB5oyPil7MIwkAACTfiem"
  ],
  [
    76,
    "eNpjYBiugCOBgQnGdvhjwcKEWymTAgMjjK3ApMDOiFsp48IjDhueqDM8PBpR8IFJgam9T8cCl9rASQounGoOJ4SUUjoY5RldfCbidINAq4ASD1C5pKCSCyPHQSEVj2ac/nLqEDTy/GCX0jFfiaFF4afwE58GHEpZFF04Jko0CCi5eAgyNAm4dDKpOOAKAkklFo+eBB5BJTWOhoMTGF2AbsAVBOy8TMpucszHJgo+PuBQoDDPpuMSw0gCAAi0Kxo=",
    "eNpjYBiugEOBgQnGdvhjwcKEWymTAgMjjK3ApMDMiFspo+IRhw1P1BkeHo0o+MCkwNTep2OBS23gJAUXThWHDiEllw5GeUYWj4k43SDQKqDEAlIuqOTCyHFASMWjEae/nDoEjTw/2KV0zFdiaFH4KfzEpwGHUhZFF46JEg0CSi4eggxNAi6dTCoOuIJAUonFo8eBQ1BJhaPBYQKjS6OQCq4gYOdlUnaTYz42UfCxg0OBwiybjksMIwkAAI97KCo="
  ],
  [
    89,
    "eNpjYBiugCOBgQnGdig8IMCBWymTAgMjjK3gKiDDglsp48IjDhueqDM8PBpR8EGphUvOYsMDXGoDJym4cKo5nBBSSumQcmIVNHLB6QaBVgElHqBySUElF3ZFFo+JSjw4/eXUIWjk+cEupWO+Eot/8xP/iUa4lLIounBMlGgQUHLxEGRSYBRS4ZiIMwgklVg8ehJ4BJXUOBoFHFmFWTwm4AoC9l4mZTc55mMTBR8fKDzQVPFJ2YNhJAEA0ysp1w==",
    "eNpjYBiugIOBgQnGdig8IMCBWymTAgMjjK3gKsDDglspo+IRhw1P1BkeHo0o+KDUwiVnseEBLrWBQgounCoOHUJKLh0STqyCSi443SDQKqDEMgmoHKiIXZHBY6ISTjdwOHUIGnl+sEvpmK/E4t/8xH+iES6lLIouHBMlGgSUXDwEmRQYhVQ4JuIMAkklFo8eBw5BJRWORgEHViEWjwm4goCdl0nZTY752ETBx8CAbcr4pOzBMJIAAJ70Jpc="
  ],
  [
    94,
    "eNpjYBiugCOBgQnGdigQ4GDBrZRJgYERxlZwkeBjwq2UUfGIw4Yn6gwPj0YUfFAUYeWXiSjApTZwkoILp5rDCSGllA6BSUwdM5VwukGgVUCJB6hcUlDJhSOQQcVjIhtOfzl1CBp5frBL6ZivxPz+4Cf1EzNxKWVRdOGYKNEgoOTiIQgMhE4hFo8GXEEgqcbi0ZPAI6ikxtEgoNDU2aTigSsI2HmZlN3kmI9NFHx8oEDA0aZScAnDSAIAbNIpbA==",
    "eNpjYBiugIOBgQnGdigQ4GDBrZRJgYERxlZwkWBjwq2UUfGIw4Yn6gwPj0YUfFAUYeWXiSjApTZQSMGFU8WhQ0jJpUNgEhPHRCWcbhBoFVBimQRULqjkwhHIoOIxEacbOJw6BI08P9ildMxXYn5/8JP6iZm4lLIounBMlGgQUHLxEAQGQqcQi0cDriCQVGLx6HHgEFRS4WgQUGDqZFLxwBUE7LxMym5yzMcmCj4GBqyjSaXgEoaRBADt5iXM"
  ],
  [
    96,
    "eNpjYBiugCOBgQnGdigo4GDBrZRJgYERxlZwceBjwq2UceERhw1P1BkeHo0o+KDowMovE1GAS23gJAUXTjWHE0JKKR0C+5g6ZirhdINAq4ASD1C5pKCSC0dgk4rHRDac/nLqEDTy/GCX0jFfifmF4yf1EzNxKWVRdOGYKNEgoOTiIcjAotApxOLRgCsIJJVYPHoSeASV1DgahBWYOoFuwBUE7LxMym5yzMcmCj4+UPDA0aZScAnDSAIAZYsq+g==",
    "eNpjYBiugIOBgQnGdigo4GDBrZRJgYERxlZwcWBjwq2UUfGIw4Yn6gwPj0YUfFB0YOWXiSjApTZQSMGFU8WhQ0jJpUNgHxPHRCWcbhBoFVBimQRULqjkwhHYoOIxEacbOJw6BI08P9ildMxXYn7h+En9xExcSlkUXTgmSjQIKLl4CDKwKHQKsXg04AoCSSUWjx4HDkElFY4GQQWmTiYVD1xBwM7LpOwmx3xsouBjh4IHjiaVgksYRhIAAHLLJ1o="
  ],
  [
    69,
    "eNpjYBiugCOBgQnGdrB4wMGCWymTAgMjjK2g0MHHhFsp48InDhueqDM8PBpR8EHBiZVfJqIAl9rASQounGoOJ4SUUjrkFZk6ZirhdINAq4ASD1C5pKCSC8eFJhWPiWw4/eXUIWjk+cEupWO+Eov6wU/qJ2biUsqi6MIxUaJBQMnFQ5BJgKFTiMWjAVcQSKqxePQk8AgqqXE0TlBg6gS6AVcQsPMyKbvJMR+fKPj4QMUDR5tKwSUMIwkAAGo/K6E=",
    "eNpjYBiugEOBgQnGdrB4wMGCWymTAgMjjK2g0MHGhFspo+IRhw1P1BkeHo0o+KDgxMovE1GAS23gJAUXThWHDiEllw55RaaOiUo43SDQKqDEAlIuqOTCcaFBxWMiTjdwOHUIGnl+sEvpmK/Eon7wk/qJmbiUsii6cEyUaBBQcvEQZBJg6BRi8WjAFQSSSiwePQ4cgkoqHA0TFJg6mVQ8cAUBOy+Tspsc87GJgo8dCh44mlQKLmEYSQAARloo9Q=="
  ],
  [
    91,
    "eNpjYBiugEOBgQnGdihw4GDBrZRJgYERxlZwecDHhFspo+IRhw1P1BkeHo0o+KAowMovE1GAS23gJAUXTjWHE0JKKR0CHUwdM5VwukGgVUCJB6hcUlDJhcOFScVjIhtOfzl1CBp5frBL6ZivxPyI8ZP6iZm4lLIounBMlGgQUHLxEAT6sFOIxaMBVxBIKrF49CTwCCqpcTQINDB1Nql44AoCdl4mZTc55mMTBR8fKHzgaFMpuIRhJAEA5ocprA==",
    "eNpjYBiugIOBgQnGdihw4GDBrZRJgYERxlZwecDGhFspo+IRhw1P1BkeHo0o+KAowMovE1GAS22gkIILp4pDh5CSS4dABxPHRCWcbhBoFVBimQRULqjkwuHCoOIxEacbOJw6BI08P9ildMxXYn7E+En9xExcSlkUXTgmSjQIKLl4CAJ92CnE4tGAKwgklVg8ehw4BJVUOBoEGpg6mVQ8cAUBOy+Tspsc87GJgo8dCh84mlQKLmEYSQAAjeMmzg=="
  ]
]
XP=["eNrdkrFKA0EQhv/dW+IiEfa2kJBC1s3ZW1hYjnGLs5E8QkpbO8tdUbgFwdw9gVhZWlqmCOQ1rhBsfYRcITZ7gqkEp5oZPob55x/gv4YE+FfqYdRxi7ZrZvhIUW7Avgs1EpUlQAjG++au6PV9gnZdH41uxKHbtTv7B0BQKTnjxkmQRNlwwdVikKMMfElViqp7ZUUDcVtcKMvkJZMoyoAh9eiaVrlmn/pMF481wktYoynoDm8p2q0na/jcRO2kJ0HPiNpMMes5AbOifID0LhpBRiPCxU6TNAnKsj0+oWF2Pj5ZXD+dzpfwY3c1YCv1sxlsC+P871H6k8/aAM5GLh0=","eNrdkrFKxEAQhv/dDLrIKZst5LhqXWNvYZFyPBeN3T2Cdj7GRhSyIGjyBGJl6SMceA+SQrD1ES6F2GwErQSnmhk+hvnnH+C/hgLkZxpg9WGPfmhmeE9RaSG+Cj2lxjFAJOTY3BW/vGXoX9uDaUl7fstt7u4AtU7JhbRegRWqTpLUQeaoarnkJkX1rXbUga6Lc+2EOhUKRVVjwiO65k1uxIc5NsV9i/oZZ+gKvkGZosN6qkXIbTReBSZ+QjR2jsXICeCouoMKPlpiaxDh46BJ2QQV2bbc50l2Mjt6uHwsL5YIM3+1IVb6ezPEL4wLP0f5Tz5rDYCwK/s="]

def row_from_pair(pair,kind):
    row=np.zeros((19,345,3),np.uint8)
    for t,encoded in zip((180,255) if kind=='adena' else (235,255),pair):
        mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(encoded)),np.uint8),count=19*345).reshape(19,345).astype(bool)
        row[mask]=(t,t,0) if kind=='adena' else (t,0,t)
    return row

class Reward06323Tests(unittest.TestCase):
    def test_disputed_adena_native_values(self):
        for amount,lo,hi in ADENA:
            with self.subTest(amount=amount):
                row=row_from_pair((lo,hi),'adena')
                self.assertEqual(recognise_small_adena(row),(amount,))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('native amount')):
                    self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',f'You have earned {amount} Adena.')])
                self.assertIsNone(recognise_small_adena(row[:,30:]))

    def test_198_xp_original_partial(self):
        row=row_from_pair(XP,'xp')
        self.assertEqual(recognise_padded(row),(198,6))
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.recognise_small_reward',return_value=None),patch('tracker.single_ocr',side_effect=AssertionError('native XP')):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line','You have acquired 198 XP and 6 SP.')])
        self.assertIsNone(recognise_padded(row[:,30:]))
        damaged=row.copy();damaged[-1,100]=(255,0,255)
        self.assertIsNone(recognise_padded(damaged))
