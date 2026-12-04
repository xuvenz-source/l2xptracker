"""Five additional native vital-mask pairs from final 0.63.45 bundle.

Eleven other samples repeat exact foreground pairs in the earlier 16-case
cohort. Labels were visually checked at both thresholds; original fill
retained. No additional glyph training.
"""
import unittest
from test_vital_miss_evidence import gray_for
from test_native_vital_1536 import CASES as EARLIER
from vital_digits import decode,recognise_vital_gray,native_miss_evidence

CASES=(
    ('hp',358,370,0.9738562091503268,'eJzlklEOgDAIQ2nvf2ijmV1BPxzxx0iyAenCC4yIfxjJ08PzCLhOjgDSnyPsRI5ZdR6I+bbDuWNYAGnLEGgWo6DjpKfyjUZSD5o3q/4eQ3ll2L3IqH9aGRdm589td3cHjvkDWZ/ddtbqG7YB8MwAzw=='),
    ('hp',360,370,0.9803921568627451,'eJzlUlsOwCAIo73/oZdsvPlRk/1sJAJaaSMi8g8jadnt4XtknNQk8HUJJzcJy57AthK+rTOIE5UmYLu7blBGRnnRQOnlmcbsRycaT3xNI/lNDedG1HfO0rqTP7fZ9RnWCEg7l4J/0S7ZZADI'),
    ('mp',42,367,0.1111111111111111,'eJzlkcEOwCAIQ2n//6N3UBDLDXZYMg4SJPKkNftTcJ3kriE1dxkXDQR9EPPMAzfpNxDnKa+UYCuAOUMyVMPBGvp95l7RsIMIL1Wxwug7bkX222PiRYbv4866D+HHiPH9eAB/gACm'),
    ('mp',34,367,0.05228758169934641,'eJzlkcEOwCAIQ2n//6O3ZCKxbAdxBxN7UNMYHhSzc0TSX+3Gm0+GMY3oxaVm+PKvzrkPnSdgj4AyAd6oMNxPWZbUcqCWog0ZrTIYO/1i1BG5z3HHxDoj5e2b7WPxj6j21wWAowCl'),
    ('mp',14,367,0.032679738562091505,'eJzlkTsOwDAIQ+N3/0N3oHyC1KEiS1UPEQGJJ+y1/iPhlReyH9Q+ZOO9YtW+Myb5jhks9kaBmaTjjNvE5tmEQYHVSfFoyiAzfWIMEM3+njE6wBAepS3xZOMs5lZ9QRdnMACb'),
)
class Native1633Tests(unittest.TestCase):
    def test_additional_pairs_not_in_earlier_cohort(self):
        known={gray_for(x[4]).tobytes() for x in EARLIER}
        new={gray_for(x[4]).tobytes() for x in CASES}
        self.assertEqual(len(new),5)
        self.assertFalse(known&new)

    def test_exact_decoding_and_original_fill_guard(self):
        for kind,current,maximum,fraction,data in CASES:
            with self.subTest(kind=kind,current=current):
                gray=gray_for(data)
                for threshold in (140,175):
                    self.assertEqual(decode(gray>=threshold,threshold),(current,maximum))
                expected=None if current==34 else (current,maximum)
                self.assertEqual(recognise_vital_gray(gray,fraction),expected)
                self.assertEqual(native_miss_evidence(gray,fraction)['pair_outcome'],
                                 'fill_mismatch' if expected is None else 'verified')
