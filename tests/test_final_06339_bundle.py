"""Foreground-only witnesses from the final 0.63.39 bundle; no chat background."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from verified_rewards_06330 import recognise
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS

SAMPLES=(
(148,'You have obtained Gloves.',(
'eJxrYGBQYACCJgYHBiaGR0AWC4gBBBwgcQUFEMlhKKBjyXFAYvscbzY5FiZJjsNNDROZFByYGDwUVDoEFByATAeBVgEllkkKTl1MHhOVWIqcJqkwcgQyKXnYsWgsVOn8pOCoomFnAVLkwsTg1KXkMUGJRciJicGRYSKTihsDg4eSSgeTgqKCGwOrgMEFJROGBxIPZ3m0SzE+kmB4PAEAdmIiNA==',
'eJxrYGBQYACCJgYHBiaGR0AWC4gBBBwgcQUFsKyhgI4lwwGJ7XO82fhYmCQZDjc1CDIpODABFal0CCg4KDAwOQi0CiixTGJw6mLymKDEUuQ0iYWRI5BJycGORWOhSucnBUcVBTsLkCIXJqAiJZAiIScmBkcGQSYVN6B1SiodTAqKCmwMrAIGF5RMgNY9nOXRJsXwSILhsAAAwEMe+Q==')),
(151,'You have obtained Varnish.',(
'eJxrYGBQYACCJgYHBiYOBQYmRoYOBiCbgYGRBUiAMAMTg8IRhw1PlBmS7hXqSFQIyoR2PG108GgUUGFkUBEQcuEUUGLpmMTRyBHIpOCpxKKxQKVTSIGBU1BFkElgEYvLhBqOQCdP4ScOAZOU3JVYFF04JjI0CCzqmKTC0bBIxaXRhYOlQ1DJgIHJU1DFQZDhiEcnU6eAwQUlE4YHEh9nebRLMbJNFLIUAgDKiyWt',
'eJwVhjEKwjAYRr/EIL9bUpciDjFkcHCo4OAYJaAdO3gBb+Du0IpIOrajk/QEHsHBA3gCQaj3sD54j5cDGh0nOHDS4AwB3QNMdPkLDjzdve1h/z7M4qUa78K3cFRIzSBk5EkaEWoqKOM61WJ6syXXGCiruGyEz4+UrdNh61xtNkZMPFXIZRNqS3ljfeEJQZkEWCnrFM7bkpcyeZkFHvHnur2MWL+K5tEPSHUkDw==')),
(151,'You have obtained Varnish.',(
'eJxrYGBQYACCJgYHBiYOBQYmRoYOBiCbgYGRBUiAMAMTg8IRhw1PlBmS7hXqSFQIyoR2PG108GgUUGFkUBEQcuEQUGLpmMTRyBHIpOCpxKKxQKVTSIGBU1BFkElgEYvLhBqOQCdP4ScOAZOU3JVYFF04Jgo0CCzqmKTC0bBIxaXRhYOlQ1DJgIHJU1DFQZChxaOTqVPA4IKSCcMDiY+zPNqlGNkmClkKAQDHZSV8',
'eJxrYGBQYACCJgYHBiYOBQYmRoYOBiCbgYGRBUiAMAMTA8MRhw1PmBmS7hXqSFgIyIR2PG104GgUUGBkYBEQcuEQUGLpmMTRyBHIpOCpwKKxQKWTSYGBU1BFkElgEYtLQw1HoJOn8BMHh0lK7kosii4cExkaBBZ1TFLhaFik4tLowsHSIahkwMDkKKjiIMjQ4tHJ1ClgcEHJhOGAxMNZHm1SjGwThSyFAEjgJBw=')),
)

class Final06339ReplayTests(unittest.TestCase):
    def test_exact_personal_loot_and_pipeline(self):
        for w,line,pair in SAMPLES:
            with self.subTest(line=line,pair=pair[0][:24]):
                row=np.zeros((16,345,3),np.uint8)
                for packed,t in zip(pair,(230,255)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=9*w).reshape(9,w).astype(bool)
                    row[4:13,23:23+w][mask]=(0,t,0)
                self.assertEqual(recognise(row,'item'),line)
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified reward')):
                    results=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(results),1)
                self.assertEqual(results[0][0],'template_line')
                self.assertEqual(parse(results[0][1]),parse(line))
                changed=row.copy()
                y,x=np.argwhere(changed[:,:,1]==255)[0]
                changed[y,x]=(0,230,0)
                self.assertIsNone(recognise(changed,'item'))
                self.assertIsNone(recognise(row[:,25:],'item'))
                self.assertIsNone(recognise(row,'adena'))
                changed=row.copy();changed[0,100]=(0,255,0)
                self.assertIsNone(recognise(changed,'item'))
