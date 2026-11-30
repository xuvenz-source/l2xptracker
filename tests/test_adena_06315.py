"""Final v0.63.15 disputed Adena glyph masks, no game background."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from small_reward import recognise,recognise_small_adena_mask,small_adena_library
from chat_native import colour_mask
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows,parse

DATA='eNq9l1GaqjAMhfcyzz4kaSzpWuabB6bC/pdwT4pgEURk9PqglqZp6N+epN/fLHb6/j6fJJzSiWM6fVkkfITGj+GvDo+YGurwTVZ6pBjxZKnjX6ZgpGach5HELXeq9EudSkPUh0vXsORgDexI0AWDYOinMyf4xZMkUSmnoKSJgzcQAFowCD7CmOzMHkQuI8RaimqJxQNluNJrK5Oh1xheNPUkrD6Jap/8VdjMQldawd2w+06Mx3DSYhy84wkCZVNlLi2MFPiIPodlrFh2hx6ohy5sEhmRhiEGagzTSsiROwq559RiWI8GOqzDEuPX+42+fk7/g0auaHTyOg0daBAMfEHWaciMBu2jQcdpyEBDbzRkpCFU06CL09BCwx7S0BUa9DYaNNGQF2jwSKMsCxUacqOhCxr6hIa+iwbNaXBFw+Y0aKAhdzSUKhoNtxONeKPxAx6Y/RXFkt1UGloqVr+uWHZ3RtqHiqW1YoUtxZJVxWr/RIXuz0jripWuioU1z6NiwU1kOwdvpaVihdTdzggdV6zjNDbOiO1WLB0Ua0f+kP354ziNlfwhIw2Z549Kse7yBx1XrNdo7FQs21IsrhVLdyuWfECxaCN/2ILGqmLxUrFoUKymVqzU1IKlm0cE/nJhMzDQpeEVKDa3IpKrIWb0l8ghUcpw8tukrACACFUA+Ew95zMwiuV0XebgTtKwzKkslhvuqK6wqr5EBRxPhvAVumIY3CP2I4UOhk4CQPJkqBr9fWEobjhsPBk8FgLsx3YwxA6JviHcsGRxjbR5MEaZCqYw1N5VPKb5sXAC8ncC6gTCZIgd8CoBcQLVRr8SeH4iCgFKd4bvJXAznAjQlcDaYVgUU88IbAjTUQKhIsAjgVgRoCsBqwjgNcQX1iYC+lYC7UECVhHQOQGZEQhVAcW1HOGQOIELjQRK+RReKp/6j174+mXCvszKp7i7fGLbTtiXKUV4oDtThKwl7LXyyeN9U/kkH6HxlgtfXC2f9AGNfRe+v9CQB9dvCnflE32kfDp84aOjF75Z+RR3l0+0u3x6A43F9RtRPb/w9bPyqbrw/fwDHuYFog=='

def rows():
    for value,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((19,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(180,195,215)):
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][m]=(level,level,0)
        yield value,row

class Adena06315Tests(unittest.TestCase):
    def test_exact_native_rows_and_pipeline(self):
        for value,row in rows():
            with self.subTest(value=value):
                self.assertEqual(recognise(row,'adena'),(value,))
                with patch('tracker.single_ocr',side_effect=AssertionError('verified glyphs should bypass OCR')):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                self.assertEqual(parse(result[0][1]),('adena','You','Adena',value,0))

    def test_conflicting_labels_and_clipping(self):
        for value,row in rows():
            for t in (180,195):
                lib={k:set(v) for k,v in small_adena_library(t).items()}
                digit='9' if value==97 else '8'
                lib.setdefault('d:6',set()).update(lib['d:'+digit])
                with patch('small_reward.small_adena_library',return_value=lib):
                    self.assertIsNone(recognise_small_adena_mask(colour_mask(row,'adena',t),t))
            self.assertIsNone(recognise(row[:,26:],'adena'))
