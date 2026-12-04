"""Native centre masks from 0.63.45 bundle 20261204T153640024157Z.
Visually transcribed all 16 retained failures. Targeted regression only.
No player frame, RGB or inferred labels. Preserve original fill values.
"""
import unittest
from collections import Counter
from font_library import VITAL_VARIANTS,status_lookup
from vital_digits import LOOKUP,decode,recognise_vital_gray,native_miss_evidence
from test_vital_miss_evidence import gray_for

CASES=(
    ("hp",362,370,0.9869281045751634,"eJzlUkEOwCAIo/3/o3fYRFt2cOy0jMTQBqWxEPGPIDmQcaycvACyvi8xmxs/E+2AWX+ssz6kpATgzd29gHtkGcJ7GupFkYjq3WsNd8i0OxrZHzJv6Sn/68x8zKHsKLQ+Peys1TfiAMoxAMQ="),
    ("hp",365,370,0.9934640522875817,"eJzlUssKwDAIa/L/H93DqkbZofYwGBXqg9gExTHuMJKWWY2nhuLkSuD9+xJBLj5SlgemnpaOfawakoCld9/gO1oh785wpT8YRHcRFEz4NxrimxrOj6rFhOs0/cMiXyOQ8Zjy5Kz+YRPVWADH"),
    ("hp",369,370,1,"eJzlklEKwDAIQ03uf+gxNl3Un9p9jQlFxTYPUs3+ESS9Kj20J+8CMV9HPOKlvxLLAWM+5qiwMqQAy931QPKoM5C83GNkL04WFGHdu9eMblX7rykj9OFP0ZSVYTt/7rvq2e0H8jyU57v7mTgA16kAxQ=="),
    ("hp",357,370,0.9738562091503268,"eJzlklEOwCAIQ1vuf+glm7KC/oBfy0gMWkhfVIB/hJnNzCcNAdS665zlAkIW4t5y3W7E29vhjKAyZEPvK0PobxEtg7Wfe4zFNF9jebtzRr5O1DuM/Kc7YtA7fy6zq94gsdVRn93PxAXiogDD"),
    ("hp",361,370,0.9803921568627451,"eJzlkkEOwCAIBNn9/6NNW6Fr5aAkPTQlETEQBgGzfwhJt04NfxrUT3YDEb+OiOQjyg0+zlHCNkSTJQwxwCl2VXpzomdp6rGUwke0F0nPTOHvMkRvMiI/csbErszc5+A3eO0sMPpvdmWtviENsoUAuQ=="),
    ("hp",364,370,0.9869281045751634,"eJzlksEOwCAIQ2n//6N3AQblIstOG4lKhPAsYvYPIxmenKhx0h1k/jkiiyaisSgLvDO3nKJC9YQDau6xwWUw5AgDQ9cTIdIPNoT1ixcYzL8djLIvGVkfKoAtXq/3gxXPjnny/gM9Pufue3YB1VgAyQ=="),
    ("hp",368,370,1,"eJzlUkEOwCAIo/3/o3eYQmE7KPGyjESF1LRaMPtHkJxZqaE1ORI4vi4R5KW+D5YFOr6to8SqIQlY7q4Hske07N3Elb7xkeSH+82EH9Vwiqoh+6ZGvP9d46HZ6bn3YY7m8B/IeLSpM1bfiAviRQDN"),
    ("hp",370,370,1,"eJzlkFEOwCAIQ23vf2gzwQwYurHPjUSLvtAmtPaPIqkiDUSO7oY/jwgHFNXnjpdzdPw0NlYLXijMCfrLWWe8VHE30SjnbzLMnWZEXvN3q+HVM+eVENpVjI8hwJ5/sTrmfgDE"),
    ("mp",24,367,0.05228758169934641,"eJzlkksOwCAIRJ25/6HbxA4o1kWhm6YshKCZx8fW/mMkFV0ed3nSE48RJh40PR/e5TnnEftxWDegiFgZUHsLO4+QBqebYUZ5hlWrgneMKmIM5x0TLzD8T3anzVpbLI/qE3YAf2AApg=="),
    ("mp",37,367,0.05228758169934641,"eJzlkVEOwCAIQ9ve/9DbMuMo8jP825oYwCY8BeA/kjTCnQCM91eW/PeIdGbPWQte9zmnSCsDzP2GaDMJyPEBZb8lVQH1DPcY63Od0UesPXzH4j7jmXfevFT6X9UBfVQAnQ=="),
    ("mp",39,367,0.05228758169934641,"eJzlkTEOwDAIA23//9FdGhdQOhSWSEWKkBl8wQD/KUmpAyxat/TgM6I8e1oLWc850UpJgWwTWP69GmuGkzUcOIvV235txsYqM/qIx4NhEvw5ZzhvrjMwz32PUVTn1wWD4wCi"),
    ("mp",36,367,0.05228758169934641,"eJzlkUsKACEMQ5vc/9CzGD+1dhZGkAGzUR7SJ6nZPSFZb+VExskOlhVtOD2aOP0L0eMGzLI3gGxA+Wjs7ItroaWdBX7CoSvaHOQ7jlyTcOy9bjbyvar+nwdzGwCi"),
    ("mp",4,367,0.006535947712418301,"eJzlkTkSwCAMA639/6NTAD6SSROTIhMVMKjQYsvsb2LeGi/IPoTRQNRMh8bZZmCFUWBD0naG5gBc2M8RK4Ps5R11GUSnd4x+43b6rufrBcZq1sdi06o+oAM9KgCI"),
    ("mp",34,367,0.05228758169934641,"eJzlkcEOwCAIQ2n//6O3ZCCxbgdxBxN7UNMYHhSzc0QyXn7jzSfTmEa04lIzfflX59yHzpOwR0CZgGhUGOEPWZbkOVBL0bqMVhnMnX4x6oixz37HxDoj8/b8Y7NtLP4R1f66AIGiAKY="),
    ("mp",38,367,0.05228758169934641,"eJzlUkEKwDAMUv//6MJosiXbCksugwql6CFWU2AfSAo3wMQ1qQufLdLxmc6FyPs+11EKDGTZgfbQ0M2pK+k1HBmoHOM1X9kDsf+V3pn/tGOx72F9U7N/2+ztT7eq+j8Gjp8Aqg=="),
    ("mp",41,367,0.05228758169934641,"eJzlkksKwEAIQ03uf+jCWD+dthTCrDouBCP40Gi2U3BkMGq4SvY+WYKAYEflzFQqywzaI+MC8wCWM87jTTfTEDODvddvpDJYXn4xdMftZY+cjxUMxO+6peFsrnf7u3/GAWivAJw="),
)

class Native1536Tests(unittest.TestCase):
    def test_threshold_masks_decode_all_visual_pairs(self):
        for kind,current,maximum,fraction,data in CASES:
            with self.subTest(kind=kind,current=current):
                gray=gray_for(data)
                self.assertEqual(decode(gray>=140,140),(current,maximum))
                self.assertEqual(decode(gray>=175,175),(current,maximum))

    def test_fill_guard_rejects_low_mana_mismatches(self):
        outcomes=Counter()
        for kind,current,maximum,fraction,data in CASES:
            gray=gray_for(data)
            expected=(current,maximum) if abs(current/maximum-fraction)<=.04 else None
            self.assertEqual(recognise_vital_gray(gray,fraction),expected)
            self.assertEqual(native_miss_evidence(gray,fraction)['pair_outcome'],
                             'verified' if expected is not None else 'fill_mismatch')
            outcomes[kind,expected is not None]+=1
        self.assertEqual(outcomes,{('hp',True):8,('mp',True):2,('mp',False):6})

    def test_new_lower_four_is_vital_only(self):
        shape=next(iter(VITAL_VARIANTS[140]))
        self.assertEqual(LOOKUP[140][shape],'4')
        self.assertNotIn(shape,status_lookup('percent',140))
        original={t:dict(v) for t,v in LOOKUP.items()}
        original[140].pop(shape)
        for kind,current,maximum,fraction,data in CASES:
            if kind=='mp' and current in (4,24):
                gray=gray_for(data)
                self.assertIsNone(decode(gray>=140,140,original[140]))
                self.assertEqual(recognise_vital_gray(gray,fraction),(current,maximum))
