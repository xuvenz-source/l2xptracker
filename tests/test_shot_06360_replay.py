"""Foreground-only replay of 0.63.60 bundle ebcb67b80bd4 row-01."""
import hashlib
import unittest
from shared_consumable import candidate_details,_blue_layout,_verified_d_grade_pair,_D_GRADE_06360_PAIR
from test_shot_06359_replay import replay

PAIR=(
    '8400003c00020100040078007000020042000020000100800200210080000100211c30100c448e5833c8100080538786109004080122482204840820402024408848220188512411214004102390122444239f00142891c890a0020b90484913e21028000a1448144850010008244489010010000012240a2048408402122244013070e03830d23910c3207800f10d1a1c80',
    '8400001c00020100040078007000020042000020000100800200210080000100211c30100c448e5833c8100000538386109004080022482200840820402020408848200188512411214004102390122404239f000428918890a0020b90484913e21028000a1448144850010008244489010010000002240a2008408402122244013060c03830d23110c3207800e10d1a1880',
)

class FinalShotEvidenceTests(unittest.TestCase):
    def test_exact_verified_pair(self):
        self.assertEqual(tuple(hashlib.sha256(bytes.fromhex(x)).hexdigest() for x in PAIR),_D_GRADE_06360_PAIR)
        row=replay(PAIR)
        layout=_blue_layout(row)
        self.assertIsNotNone(layout)
        self.assertTrue(_verified_d_grade_pair(*layout,pairs=(_D_GRADE_06360_PAIR,)))
        self.assertEqual(candidate_details(row)[:2],('Use Soulshot: D-Grade.','Use Soulshot: D Grade.'))

    def test_clipped_witness_is_not_accepted(self):
        row=replay(PAIR)
        row[-1,25]=(0,170,255)
        self.assertIsNone(candidate_details(row))

if __name__=='__main__':unittest.main()
