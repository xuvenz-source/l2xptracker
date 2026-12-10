"""Foreground-only replay of two manually verified D-grade diagnostic rows."""
import unittest
import numpy as np
from shared_consumable import candidate_details,_blue_layout,_verified_d_grade_pair,_D_GRADE_06359_PAIRS
import hashlib

PAIRS=(
    ('8400001c00020100040078007000020042000020000100800200210080000100211c30100c448e5833c8100080538786109004080122482204840820402020408848220188512411214004102390122444239f00142891c890a0020b90484913e21028000a1448144850010008244489010010000012240a2048408402122244013070e03830d23910c3207800f10d1a1c80',
     '8400001c00020100040078007000020042000020000100800200210080000100211c30100c448e5833c8100000538386109004080022482200840820402020408848200188512411214004102390122404231f000428918890a0020b90484913e21028000a1448144850010008244489000010000002240a2008408402122244013070c03830d23110c3207800610d1a1880'),
    ('8400001c00020100040078007000020042000020000100800200210080000100211c30100c448e5833c81000805387861090040801224822048408204020204088482201c8512411214004102390122444239f00342891c890a0020b90484913e21028000a1448144850010008244489010014008012240a2048408402122244017070e03830d23910c3207800f10d1a1c80',
     '8400001c00020100040078007000020042000020000100800200210080000100211c30100c448e5833c8100080538386109004080022482200840820402020408848200188512411214004102390122404239f000428918890a0020b90484913e21028000a1448144850010008244489010010000002240a2008408402122244013070c03830d23110c3207800710d1a1880'),
)


def replay(pair):
    low,high=(np.unpackbits(np.frombuffer(bytes.fromhex(x),dtype=np.uint8))[:9*129].reshape(9,129).astype(bool) for x in pair)
    assert not np.any(high&~low)
    row=np.zeros((18,345,3),np.uint8)
    body=row[4:13,24:153]
    body[low]=(0,170,230);body[high]=(0,170,250)
    # Neutral chat control is not an authorized part of the blue mask.
    row[3:15,5:18]=(140,128,110)
    return row


class DiagnosticShotReplayTests(unittest.TestCase):
    def test_verified_d_grade_pairs(self):
        for index,pair in enumerate(PAIRS):
            with self.subTest(index=index):
                self.assertEqual(tuple(hashlib.sha256(bytes.fromhex(x)).hexdigest() for x in pair),_D_GRADE_06359_PAIRS[index])
                row=replay(pair)
                layout=_blue_layout(row)
                self.assertIsNotNone(layout,'blue layout rejected reconstructed foreground')
                self.assertTrue(_verified_d_grade_pair(*layout,pairs=_D_GRADE_06359_PAIRS),'exact mask pair rejected')
                details=candidate_details(row)
                self.assertIsNotNone(details,'verified layout did not produce candidate')
                self.assertEqual(details[:2],('Use Soulshot: D-Grade.','Use Soulshot: D Grade.'))

    def test_clipped_blue_never_passes(self):
        row=replay(PAIRS[0]);row[-1,25]=(0,170,255)
        self.assertIsNone(candidate_details(row))


if __name__=='__main__':unittest.main()
