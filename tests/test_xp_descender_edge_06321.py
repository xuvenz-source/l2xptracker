"""Native edge evidence and strict clipping guards for the Small XP reader."""
import base64
import unittest
import zlib
from unittest.mock import patch

import numpy as np
from chat_native import colour_mask
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows
from xp_exact17 import recognise_descender_edge,recognise_padded

FIXTURES=(
((321,12),
"eNrVkTFKBEEQRX+1zVozgcxMoLIMUtv0AQyMl1KaZTDzBm6m2XqDnkR6QdDxBOJJNDPyDAteQD2BC2LUiBpa0Yd6fD7/A//sKsB+KgJ0sYpYAWxbes7ZAMiXNtAr49dCTyvRnKXUz59m9HjtjvdfYaV0m9t7hN5IhpYmcA8mFI1q1AkuKpsqtlzntpNSQuFR2O5WAgwTw3dRdTfmCfjEOJ2azoXhXSy0XRQuGGAnt+WjVDuCO2x8qiEG91g2su7mLmfV67KOVPHgkdYF8o3tBkSQzVAzGttZbEeXB+fyovO3B8RxONuabiT5fhH5/Xj0h6H5h/8HGUgqwA==",
"eNrVkTFKBEEQRX+1zWzNBMvMBLIsG9Q2cwAD46WURgYzb+Bkms0RehLtBQPHE4gnUUyMPMNeQU/ggBg1ooZW9KEen8//wD+7ErCfigDtdwE7gO2KXlPWA/KlDfTGNJPQ81I0ZSkO3UtGT9fu9KCHlcLN9ueEwUiCFvA8gAl5rRp0ja60sWTLVWq7LsTnDXLb3omHYWI0bVBdhDQBnxmnG9M6P76Lha763HkDzFJbPo6VI7ijuokVxOAB21qmbu5TVq1uq0Aljw3iVCDf2nZEANkENdnSnoRFdnV4Kc/avT0iLP3FfLMX5ftF5Pfj0R+G5h/+H1eAKYI="),
((292,11),
"eNrVkTFKBEEQRX+1zVozgfRMoLIM0jZ9AIONpVyaZTDzBm6m2XqDHhDpjXQ8gXiSFRMjz7DgBcTIcBfFqBE1tKIP9fhV/A/8szGA/lQEyGy6wBJgzfScswGwX1pBOuXXQk4XVnKWUjd9mtDDtTs+eFVjLt3m9h4pUjZDSxW4AxOKWiTWRi6MToYNV7ntfmlD4VHo9tYGMpfE8G2UuBvzD/hEOTlUrQv9m8UIzaxwQWns5LY8TpUjuKPap4+r95jX1ljc5ax4mVeRDPceaZ0D3+i2RwfSGaoGQz2JzeBqdG5f5P1xiTgMZ1vNRrLfN2J/Xx79oWj+Yb8CTpYr4A==",
"eNrVkTFKBEEQRX+1zWzNBEvPILIsBr1NH8BgYymXRgYzb+Bmms0RekC0N3M8gXiSlU2MPMOewcjQRTFqRA2t6EM9fhX/A/9sDKA/FQHSLdfYAqyZXnI2APZLK0iv/E7IxdpKzlLql88FPd26s6NOLbhyo4MxKVI2QysE7sGEshGJjZGZ0cmw4Tq3nVU2lB6lbu9tIHNNDN9GiZOYf8Dnysmxal0YXi3m2O9KF5TGKLflRaodwZ00Pn1cfcSqscbiIWdFy6qOZHjwSLsc+E63A3qQzlBVTPVpnBQ38yu7kbfNFnEaLseHe8l+34j9fXn0h6L5h/07Jp4qWg=="),
)


def rows():
    for expected,lo,hi in FIXTURES:
        row=np.zeros((16,349,3),np.uint8)
        masks=[]
        for t,bits in ((235,lo),(245,hi)):
            m=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),
                             count=16*349).reshape(16,349).astype(bool)
            masks.append(m)
            row[m]=(t,0,t)
        assert not (masks[1] & ~masks[0]).any()
        yield expected,row


class HistoricalDescenderTests(unittest.TestCase):
    def test_native_edge_and_pipeline(self):
        for expected,row in rows():
            for sample in (row,np.pad(row,((1,0),(7,5),(0,0)))):
                self.assertEqual(recognise_descender_edge(sample),expected)
                self.assertIsNone(recognise_padded(sample))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.recognise_small_reward',return_value=None),patch('xp_exact17.recognise',return_value=None),patch('tracker.single_ocr',side_effect=AssertionError('OCR unnecessary')):
                    out=list(configured_ocr_rows([sample],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(out,[('template_line',f'You have acquired {expected[0]} XP and {expected[1]} SP.')])

    def test_wrong_edge_and_true_clipping_abstain(self):
        for expected,row in rows():
            m=colour_mask(row,'xp',235)
            q=int(np.flatnonzero(m[-1])[0])
            left=int(np.flatnonzero(m.any(0))[0])
            self.assertEqual(q,left+74)
            for sample in (row[:-1],row[1:],row[:,26:],np.pad(row,((2,0),(0,0),(0,0))),np.pad(row,((0,1),(0,0),(0,0)))):
                self.assertIsNone(recognise_descender_edge(sample))
            for t in (235,245,255):
                damaged=row.copy();damaged[-1,q+1]=(t,0,t)
                self.assertIsNone(recognise_descender_edge(damaged))
            damaged=row.copy();damaged[-1,q]=0
            self.assertIsNone(recognise_descender_edge(damaged))
            damaged=row.copy();damaged[-1,q]=0;damaged[-1,q+1]=(255,0,255)
            self.assertIsNone(recognise_descender_edge(damaged))
            damaged=row.copy();damaged[-1,q]=(235,0,235)
            self.assertIsNone(recognise_descender_edge(damaged))
            damaged=row.copy();damaged[0,left]=(255,0,255)
            self.assertIsNone(recognise_descender_edge(damaged))
            damaged=row.copy();damaged[:,0]=(255,0,255)
            self.assertIsNone(recognise_descender_edge(damaged))
