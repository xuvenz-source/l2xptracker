"""Verified XP split-stroke zero and clipped-row guard from 0.63.19."""
import base64
import unittest
import zlib
import numpy as np
from chat_glyphs import reward_candidate

FIXTURES = [
(1, "eJzFkLFKQzEUhk9yj9yoVU+uHTpcJA0ZHB0cOpW0ZMh9A1c33e7oGKtCBAWv+AA+SqHiA/gEgi9iQOjQIO3Wf8k5yXf+E36A7UsBiL+KAwS5YEVIl9QethkqAuCysQOCx3TSwJHKbQvJFy9Pxd2Je7v87u/SaawvblALmZHM+ltSDBTTXlCFsXZMIxeY1q1q2rex8lCJztgo0aGCTrMSPvIPDPeUa8p5g/517I7muqy57+De7ueu9EDacXAz05AGK3nkxoep2sldBUapz0CzygSZsuMmVXYIMMtQ7J2LZxgd9K6+Jp/h+Cfley3fR209yW2XM/8/rYpvjrLN0XX6BSklKgo=", "eJzFkE9KQzEQxifJSKNUnbx28RYPSUMWLrtw0ZWkJYv0Bl3qTnc9Qqx/iKDgEw/gUQr1BJ5A6EUMCF00iN35bTKT/Oab8AH8vzSA/Kk4QFQrEDFf0vxoXqAyAm4aVxM85pNqT7q0FYqvXp7E7Yl/u/zq79NpamYjNFIVJHPyhjQDzUyQVGGqPTPIJeZ125r0XaoCVLK1Lin0qKE1TMBH+YHBgfahs5xieD33x0vTaXho4c6J0pXuyXgOfmGnZMApnrgNcaL3SleJSZkhGFbZqHJ23ObKDQAWBYrdM/kMw8Pu1ef4IfbWOd9r9T66aMal7Wbm96dt8d1Rtjv6l74B73MpIA=="),
(4, "eJzVkLFKQzEUhv+ThmsqUnIvHaQUTENGhwodHBzSEsptn6KObj7CqaLERbnODj6Kbo4+QsUX8BEMCIU2Cq79z3Jy8p2fPwF2ShqQPx0B/nLM9JKG6rT1lKHSQ6wPRi4QGFAHQqrcluLy/G1Krw92PvyCjt3QOT4TEMljW8/ORw3WaJxUhQodi0ZQKpOhg30T2g5tWT+aAGmFRt2AcfLLu260ddcrd+VmRxaTsnVPrmZvxCpD1SSWlmDHlYslBmoZqHLeaMqzShFUc4gSd5VXDKYqdSb9oeFtVBQ9OeV+cTu6MJ9+8cGEUXzvD/d0brve+fMmE/0fRZZtU98bzCr0", "eJzVkLFKA0EQhv/ZG86NBNk7LIIE3CxbWkRIYbkJi1zyFLG0yyNMBHVthLO28FEUG0sfIb6JB0LArIKt/zSzs9/8/LvAv5IB+KsjIKymQs/dUJ8VjxnKAWp7sLxEFED3FevcltL64q2kl1u3GK9g0mE8OBkqqM5jV08+JAMxaD1r1rHv0CrqymboaN/GnkePmwcbwU4ZNC0Epz+869o4X2z8lZ8fO8yq4p58I8Fik6F6lipHcNPapwojvY5U+2AN5VkZUbcDVLirgxYI1V1nuz+0souq8ojPZVDeTC7ta1h+CGGS3ofjPZPbbnd+vclEf0eRZfuuT+7XKWA=")
]

class SplitZeroEvidenceTests(unittest.TestCase):
    def test_native_xp_candidate_and_edge_guard(self):
        for index,lo,hi in FIXTURES:
            row=np.zeros((16,345,3),np.uint8)
            for t,data in ((235,lo),(245,hi)):
                m=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(data)),np.uint8),count=16*345).reshape(16,345).astype(bool)
                row[m]=(t,0,t)
            expected=(420,18) if index==1 else None
            self.assertEqual(reward_candidate(row,'xp'),expected)
