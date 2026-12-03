"""Exact foreground pairs from 0.63.37 final 15-minute snapshot, no background."""
import base64
import zlib
import unittest
from unittest.mock import patch

import numpy as np
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows, parse
from shared_consumable import recognise_d_grade, _blue_layout, _verified_d_grade_pair
from verified_rewards_06330 import recognise

SHOTS=(
    (1, 'eJxrYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAS3twlMYOFgVPJQYmnhUHBQUHHo8FBi7AhUEVR0YBFQniCk4qI8n8FEY+KJCQuYuCd4eAo/EtBg4BLxEPEIYGTgUHHpZGQQYGAQUuFS8HBoYRJScmEsKHhgYXDJUuCwQgXDR14pmQYAjoseXw==',
        'eJxrYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAQ3twlMYOFgUPJQYmjhUHBQUHDo8FBg7AhUEVR0YBFQniCkwqI8n4FFY+KJCQuYuCd4eAo/EtBg4BLxEPEIYGTgUHHpZGQQYGBgUuFS4HBoYRJScmE0SDhgYXDJUOCwQgVDIq+URAMAWsUchA=='),
    (8, 'eJxrYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAS3twlMYOEQVPJQYmnhUHBQUHDo8FBiPhGoIqjowCKgPEFIxUV5PoOJxsQTExYwcU/w8BR+JKDBwCXiIeIRwMjAoeLSycggwtAqpMKl4OHQwiSk5MJY8PGBhcElS4HDChUMH3mlZBoAv18ftw==',
        'eJxrYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAQ3twlMYOFgVPJQYmjhUHBQUHDo8FBg7AhUEVR0YBFQniCkwqI8n0FEY+KJCQuYuCd4eAo/EtBg4BLxEPEIYGTgUHHpZGQQYGAQUuFS4HBoYRJScmE0KHhgYXDJUOCwQgVDIq+URAMAY7Mc1Q=='),
    (9, 'eJxrYWCwYWBiZGBhqGD4wMDE4MTAoMDAyNDAxKDI0AJkKMoYCPC49EUYnxBgaAhubxOYwMLBqOShxNLCoeCgoODQ4aHE2BGoIqjowCKgPEFIxUV5PoOIxsQTExYwcU/w8BR+JKDBwCXiIeIRwMjAoeLSySggwsAopMKl4OHQwiSk5MJYUPDAwuBSpcBhhQqGj7xSMg0A4aEfNA==',
        'eJxrYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAQ3twlMYOFgUPJQYmjhUHBQUHDo8FBg7AhUEVR0YBFQniCkwqI8n0FEY+KJCQuYuCd4eAo/EtBg4BLxEPEIYGTgUHHpZGQQYGBgUuFS8HBoYRJScmE0KDhgYXDJUuCwQgXDQ14piQYAaL0dbA=='),
)
ADENA=(
    'eJxrY2BQYACCJgYHBiZGdjlGhgYGBiUGBgGQoCMQMzK3zGQ84MDAICXnws3nVMBv+1zocHuDk4bDwsfdfKySSiwOk1J4Jjt4Cqs5KIooBE5WcWjkCGRSOKnEorEgpVNIQaBLwAVIHWjRaBRWmc8kEjjJ5acAh8sPO5efwgpOIg6dgh2MXBqdSg4dLEoMgkoOnQKKkxRcZhxjOKniMtHAhUmIRSDQwKVToOKCkk3iA5uP8zz65djbZTjU+5VMGgCi1DCY',
    'eJxrYmBQYACCJgYHBiZGdhlGhgYGBiUGBgGQoCMQMzK3TGQ44MDAICTjws3nVMCn+1zocHuDk4bDwsfdfKySSiwOk1J4Jjp4Cqk4KIooBAKpRo5AJoWTSiwaC1I6hRQEugRYgJRDi0ajsMp8JpHASS4/BThcfti5/BRWcBJx6BTsYOTS6FRy6GBRYhBUcugUUJyk4NJxjOGkistEBRcmIRaGQAWXToGCC0omiQ8sPs7y6Jdjb5fhUO9XMmkAAAVFLtA=',
)

def row(pair,shot):
    width,left=(129,24) if shot else (169,23)
    image=np.zeros((19,345,3),np.uint8)
    for packed,t in zip(pair,(230,255) if shot else (180,255)):
        mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=9*width).reshape(9,width).astype(bool)
        image[5:14,left:left+width][mask]=(0,170,t) if shot else (t,t,0)
    return image


class Snapshot06337Tests(unittest.TestCase):
    def test_three_missed_d_grade_rows(self):
        for n,*pair in SHOTS:
            with self.subTest(row=n):
                image=row(pair,True)
                self.assertTrue(_verified_d_grade_pair(*_blue_layout(image)))
                self.assertEqual(recognise_d_grade(image),'Use Soulshot: D Grade.')
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified shot')):
                    result=list(configured_ocr_rows([image],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(result,[('template_line','Use Soulshot: D Grade.')])
                self.assertEqual(parse(result[0][1]),('consumable','You','Soulshot: D Grade',1,0))

    def test_d_grade_pairs_reject_changed_threshold_and_clipped_ink(self):
        for n,*pair in SHOTS:
            with self.subTest(row=n):
                image=row(pair,True)
                changed=image.copy();y,x=np.argwhere(changed[:,:,2]==255)[0]
                changed[y,x,2]=230
                layout=_blue_layout(changed)
                self.assertFalse(layout is not None and _verified_d_grade_pair(*layout))
                self.assertIsNone(recognise_d_grade(image[:,25:]))
                changed=image.copy();changed[0,100]=(0,170,255)
                self.assertIsNone(recognise_d_grade(changed))

    def test_109_adena_pipeline_and_negative_witnesses(self):
        image=row(ADENA,False)
        expected=('adena','You','Adena',109,0)
        self.assertEqual(parse(recognise(image,'adena')),expected)
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified amount')):
            result=list(configured_ocr_rows([image],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0][0],'template_line')
        self.assertEqual(parse(result[0][1]),expected)
        self.assertIsNone(recognise(image[:,24:],'adena'))
        self.assertIsNone(recognise(image,'xp'))
        changed=image.copy();y,x=np.argwhere(changed[:,:,0]==255)[0];changed[y,x]=(180,180,0)
        self.assertIsNone(recognise(changed,'adena'))
