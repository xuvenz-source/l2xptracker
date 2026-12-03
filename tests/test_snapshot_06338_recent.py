"""Foreground-only evidence from the 0.63.38 30-minute snapshot."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows,parse
from verified_rewards_06330 import recognise
from party_item_suffix import recognise_details

SAMPLES=(
('xp',12,206,'You have acquired 284 XP and 10 SP.',(
'eJxrYGBQYAADDgYm5nYmFj4gs8GxwfKgAJBmgAIORiUJQaA6JmYGJhaGZkGmwxN6mJvlXKYkPmDpWKDRIRNRwaLEIcjF5MLRCFTMwCnk4NEgyNLwSIFTQEGgQ8FFoFVAiWWSAkuTiqegEkO7EiMng4pHg5OCIYOTiEPHJP+GSRwTVWo6WJT+8FmwTFRi5GgQZ+QIZFJxUGDxUHKZyKSg0KGg0aDkAlTBEMACtGaiBIMgQ6eQA0cjk0KjEJClAHSvo4DBBSUThgcmhos92aXYjzMxeDAucWt42FDIAvMJwk/ogAmXBDBk0AAAfzMv6A==',
'eJx1kL1KA1EQhWdnB/ZGJN67WAQRGYYtUhpIEbubcJGk087WR7C3mCiSa+cuPoCgD+JPYesj6HtYOIgiBPyaOXAOzJxRAIZvHGC5Quib1KkePHmb8IMrZBAshyUgQRnw5WazvNxLt6fvlO+GefdkQuLCBia3tDD06hg1kD5zz7PPnPyVF+qYLpqFF1hJ4aCZ64xHMNuOudvSzrXNeSb57E+oNVurwh1jE5nmklpkyDxUSZaAI7I17QACXNfRKcKyNsV279Tvv8kYHsej+0W1U72i3fJwqB96Rr9N/jqtg/8Z9pk1vgCmDS2J')),
('adena',9,153,'You have earned 90 Adena.',(
'eJxrY2BQYIAAFnY+RoYGBgYlBgYBqBATmyfjAQcGBikZF24+pwI+mdB2fiYRh4WPu/lYJZVYHCal8DQqqfk0cikECqs4NHIEMimcVGJxnCik4tAq4NIppHCgRaNRWGU+8zOPzk8Kdh12Lj+FFZxEHDoFOxiZVFwaBRhcBJUcOgUUJyW4dBxjOCiklNDBqMIQaODSKVBwQckk8YFNpqCcDTsfh3q/kkkDADSIKAM=',
'eJxrYGBQYIAAFnY+RoYGBgYlBgYBqBATiyfDAQcGBiEZF24+pwI+mdB2fiYRh4WPu/lYJZVYHCa5cDQqqXg0cikECqk4NHIEMil4AoUnAjmtAiydQgoOLRqNwirzmZ95dH5SsOuwc/kprOAk4tAp2MHIpOLSKMDgIqjk0CmgOEnBpeMIQ6OQkkMHowpDoIJLp0DBBSWTxAc2mYJyJux8HGr9SiYNAJeBJcs=')),
('xp',12,206,'You have acquired 284 XP and 10 SP.',(
'eJx1kLFKQ0EQRe+bN+hGJO4+BIOILMMrUkZIYbkJiySddrZ+QjoFi4kiWbu84AcI+iMiWOcTot9h4SKKEPA0c+FemDujgMc3BlTOiNtZ6kCvXmye+MEU0nE5RyWIUTp6nW+Xt4fx4WLF6bGbDs4vWYzbomimOYxWFYI61g/fst6mXrR3VngBvqnHVjCTwqAe6dBPMNwNab6jC9PU1wny2T7mJtu6V5gzqoPnkcSGPJLvqsTEglPOa5oOHO6rYJQwrbLyue/A9pbSx6p/9DTe2N98o9zl+UTfdcK/l/zdtA79Z+TPrPEFer8uhQ==',
'eJx1kLFKA1EQRe/ODuYlSHy7pAhi8Ri2SGkgRcqXsEjSaWfpL1gKFhOD+OyywQ8Q9EMUwdpP0P9I4SBKIOBp5sK9MHNHgYAfHCi/I3RN6kSvXr1N/OIy6ReWoxzEyAt6W+3ny279cPHJ6XGQjs7HLK7ooHYLC6NdxqiedRraPvgUan/rhdfgm2ruBUvJHKqZ2UNMezGtDnTtmuo6QTadMTdmaytzZ1TFwDOpGwpIYaBSJxacsq1p+ihwX0anhEVpKti9E3/8ISO8jIZP873D1jvZLc8n+qWX/Ndk22kX+s+wz+zwDUpeLQM=')),
)
IRON=(
'eJxrYGBgZGFoYGDhY2BgKGDgAJICDkDCAUhwODBseHjAMN9iGo8NS2A3I8NijkYFhgkOngIKDi4sHQIaHB1CDK0iLBMVXFhcNBqZOjg6ZTgCnTyFnzi4OAGlf3QKKLSKuEClGTo4JjIxTHDxFGAB6ebwYOy4eMDwsMlEPhM+x46GguYJAOstIkE=',
'eJxrYGBgZGFoYGDhY2BgMGDgAJICDkDCAUhwODBseHjAMN9iGo8MS2A3I8NijkYFoLSngIKDC0OHgAZHhxBDqwjLRAUXFheNRqYOjk4JjkAnT+EnDi5OQOkfnQIKrSIuUGmGDo6JTAwCLp4CLCDdHB6MHRcbDA+bTOQx4XPsaDBoFgAAfGcf0w==',
)

def mask(packed,h,w):
    return np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)

class Snapshot06338RecentTests(unittest.TestCase):
    def test_complete_rewards(self):
        for kind,h,w,line,pair in SAMPLES:
            with self.subTest(line=line,pair=pair[0][:20]):
                row=np.zeros((19,345,3),np.uint8)
                low=235 if kind=='xp' else 180
                for packed,t in zip(pair,(low,255)):
                    row[5:5+h,23:23+w][mask(packed,h,w)]=(t,0,t) if kind=='xp' else (t,t,0)
                self.assertEqual(recognise(row,kind),line)
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified reward')):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                self.assertEqual(parse(result[0][1]),parse(line))
                changed=row.copy();y,x=np.argwhere(changed[:,:,0]==255)[0]
                changed[y,x]=(low,0,low) if kind=='xp' else (low,low,0)
                self.assertIsNone(recognise(changed,kind))
                self.assertIsNone(recognise(row[:,25:],kind))

    def test_iron_ore_suffix_has_no_recipient_identity(self):
        row=np.zeros((19,345,3),np.uint8)
        # Synthetic first-word ink only: no source character-name pixels.
        row[5:14,24:54]=(0,255,0)
        for packed,t in zip(IRON,(230,255)):
            row[5:14,60:184][mask(packed,9,124)]=(0,t,0)
        with patch('paired_glyphs.paired_word',return_value=None):
            self.assertEqual(recognise_details(row),('Iron Ore',None))
            changed=row.copy();ys,xs=np.where(changed[:,60:,1]==255);changed[ys[0],xs[0]+60,1]=230
            self.assertIsNone(recognise_details(changed))
            self.assertIsNone(recognise_details(row[:,61:]))
