"""Paired foreground-only Adena witnesses from 0.63.38 bundle."""
import base64
import zlib
import unittest
from unittest.mock import patch

import numpy as np
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows,parse
from verified_rewards_06330 import recognise

SAMPLES=(
    (87,
     'eJxrY2BQYIAAFnZ7hgMODAyCDAwcUCFGpgSHAgEGBrb2iczHJ8xh7pd9ePhAh4KITeHjA4tNHGaI+TROUHE5OcGEg1XSyIXDoFVASWaSgouloJILOwuTisdENhZFF475Kj/k7Vz8JzIlM/wUfuLfyBHIpOKmwMIxUYjFoaNByaVRSMHZ5ECnYQ9jU4rLQQO1BIlgA5eZAhUflGwSH9hUCsrZsAuwCB+fKOcAAMD0LVE=',
     'eJxrY2BQYIAAFnZ7hgYHBgZBBgYOqBAjk4JDgQADA1u7INPhCXOY20UTDx/oUBCxKUw8sFjFoUPIp3GCisvJCSYcrJJGLhwCrQJKPJMUXCQFlVzYWZhUPCaysSi6cMxU+SFv5OI/kUmR4afwE59GjkAmFTcFFo6JQiwOHQ1KLo1CCs4qBzoNexibUlwOCiglCAQauMwUqPigZJP4wKZSUM6GXYBF+PhEOQcAYl4qMQ=='),
    (96,
     'eJxrY2BQYIAAFnZ2hgYHBgZBBgYOqBAjkxJDgQADA1u7INPhCXOY20UTDx9oZRCxKUw8sFjFoUPIp3GCistJAcUaVkkjFw6BVgElnkkKLpKCSi4cgU0qHhPZWBRdOGaq/JA3cvGfyPhF4afwE59GjkAmFTcFFo6JQiwOjBxKLo1CCs4qBzoFexibVFwOCjClMAQauHQKFFxQMkl8YJMpKGfDzs8ifHyilAMAO7YpWQ==',
     'eJxrYGBQYIAAFnZ2hgYHBgZBBgYOqBAjkxKDgQBQql2Q6fCEOcztoomHD7QyiNgUJh5YrOLQIeTRKKDi0imgWMMiqOTCIdAqoMQyScGFE8QJbFDxmMjEoujCMVPlh7yRi/9Exi8KP4Wf+DRyBDKpuCmwcEwUYnFg5FByaRRScFZx6BTsYGRScWkUYFJhCFQAGlpwQckk8YFNpqCcCTsfi7D7RCkHAHgYJfk='),
)

class Bundle06338Tests(unittest.TestCase):
    def test_exact_adena_pairs_and_pipeline(self):
        for amount,*pair in SAMPLES:
            with self.subTest(amount=amount):
                row=np.zeros((19,345,3),np.uint8)
                for packed,t in zip(pair,(180,255)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=9*154).reshape(9,154).astype(bool)
                    row[5:14,23:177][mask]=(t,t,0)
                expected=('adena','You','Adena',amount,0)
                self.assertEqual(parse(recognise(row,'adena')),expected)
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified amount')):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                self.assertEqual(parse(result[0][1]),expected)
                self.assertIsNone(recognise(row[:,24:],'adena'))
                self.assertIsNone(recognise(row,'xp'))
                changed=row.copy();y,x=np.argwhere(changed[:,:,0]==255)[0];changed[y,x]=(180,180,0)
                self.assertIsNone(recognise(changed,'adena'))
                changed=row.copy();changed[0,100]=(255,255,0)
                self.assertIsNone(recognise(changed,'adena'))
