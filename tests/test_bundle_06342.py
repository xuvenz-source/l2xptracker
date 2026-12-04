"""Exact foreground-only replays of visually inspected 0.63.42 bundle rows 01–04."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS
from verified_rewards_06330 import recognise

SAMPLES=(
("xp",12,207,4,23,"You have acquired 484 XP and 19 SP.",("eJx1j7FKA0EURe8bRvIIIrNTqASRt5MVLCOksLCYhcFsSnsLf0ErC4tJqp1u9w8k+gF+QgrB1k9YIb8huIhiETzV5Z7qREDwDUNhpvReP6NfX3Q14PGDpnaXG4Ao+gXk1b9sxuje2pPD+x13OnSD/WPiUuW+WhghCLmKjb1pjgI5rcxSl3ylZO5QudBaCXdiGhVqnVNSZqVD86CbkMYb/3nQ3a6LZHiEa50Hbk3MJNnA0UpcIVkxwCPrOnMTOLJFzFCUquiX71VpJu9uim569jQfjPocMD1fxo94vvxN+YvaIv4naOv5AricMfg=","eJx1jzFKA1EURe97fMlHJPyZIkpI8eZnBMsIKSz/wCdOSns3oZWFxUuqmW5mBxJdgEtIIdi6hBGyDcFBlBTBUx3uqa4Cgh8sGNdshr1q2E66Cgj4xVB7YhuASMMKeAuvuym69/b87OHIXxz7wWhItuAslCsnBCFfWpdKM4nkDbu1KewNy1JQ+tiyxHtxyrEyGVXsNibqo2liPd2Fr9PubpvXzo5xa7JoW2gidRqtpqIb1Kk44MmaKvEzeEpzTZAT572FPhVu9uHn6OaXz8vBGAuGpZeFfurV+u/K/tQB+l+gg+Ub4pgw5A=="),("xp","You","XP / SP",484,19)),
("adena",9,169,3,23,"You have obtained 182 Adena.",("eJxrY2BQYACCJgYHBiZGdhlGhgYGBiUGBgGQoCMQMzK3ODIecGBgkJJx4eZzKuDTfS50uL3BSaFh4eNuPlZJJRaHSSk8kx08hdUcFBc4BAqrODRyBDIpnFRi0ViQ0imkIFDg4AKkDrRoNAqrzGcSCZzk8lOAw8XBzuWnsIKTiEOnYAcjl0ankkMHi1KCoJJDp4DiJAWXjmMMJ1VcJhq4MAkmMAQauHQKFFxQMkl8YPFxlke/HHu7HYd6v5JJAwCAYzCS","eJwViLEKglAUQK/2IimQpzlKvB4SLm0NTXGVO+ToH9gf+AlPCfTRIDm2VH8S1NLWJwQNzY1t2YHDgVMCCOgoAcE0Br4BCkAC8P+MOo3eNoILArg+jew4t+dv91qpWKjza2f3HcmwJWuPiRvgVGHUpbBSUySShadAu4LnyLrgNizGwdH00pa+3CJc0XcsYg+1UxvDUEusmcwciZpPW0H1De4B7QWZTgapIM3zh1xsnsvPYd1MBtXKmjVyoX66ji6A"),("adena","You","Adena",182,0)),
("item",12,259,4,23,"You have obtained Necklace of Anguish Chain.",("eJyNkLFOwzAQhs+WVZyoqhyrQ2C6JB4yMGToUBbkIA/phLqxlokVJgYGpxKQDEhJRybEE/QRKtEHQDwAKqjsPAIOEhtI/MPdf/f9t5wFQHCagwbaQ0DrhpADUAIDBMstsI4L7YpeAxOuM9KlkHYE13q5TeD09Xw/vBQ3/cU4W+1uprNt8WHt8v1kyKqAgqA5UbqkDQptGTQ8ZjVWIqBFyacUJzFLH1Qt8cjMueTEB1W0KqCOiMhHM9lZXQ9Ve2i842Ym889IX9VSXaA27jIyvAUrHquF4qVHfVUgS3kQm9Jw3ipti1ImACqQhogEiKoAPHCxJrWlVLXInuMRbMK3++J2j0VP8V1/3MPcnL0ciEE8ar//84vIH/t/K/sxXzq2P8I=","eJyNkLFKA0EQhmfXRTdHCHtHitNqbrNFCosTUqSSPdliU0k6S01la2+xGzHcFcJdSivxCfIIKfIAwQcQldj7CG4Cdgp+xcz88w/DMA4AITAFDZQhoAsi5QCUQAfBcQds6wsdgl4BEyEz2E4h3TkrvdjsweT15jgdill7PsyXh2/jy439dG7xcdGFMqYgoCBKe1qj0I4FKVmFpYip9XxMcYSs/6Qqimd6yhNOImC2UTENjsgiNPZged9VzalpnddXSfGV6dsqURPUZiRZZngDTjyXc8V9i0bKhm08lsYbzhulHfdJLxwdJ4aIHhBVAhCgytZ95xNViXwtB7BM3x/t7Ihld/Khne9jYa5fTkRHDprdf36B/NH/N/lP8Q1H2D2I"),("item","You","Necklace of Anguish Chain",1,0)),
("item",9,151,3,23,"You have obtained Varnish.",("eJxrYGBQYACCJgYHBiYOBQYmRoYOBiCbgYGRBUiAMAMTg8IRhw1PlBmS7hXqSFQIyoR2PG108GgUUGBkUBEQcuEQUGLpmMTRyBHIpOCpxKKxQKVTSIGBU1BFkElgEYvLhBqOQCdP4ScOAZOU3JVYFF04JjI0CCzqmKTC0bBIxaXRhYOlQ1DJgIHJUVDFQZChxaOTqVPA4IKSCcMDiYezPNqlGNkmClkKAQDA0SVQ","eJwVhjEKwjAYRr/EIL9bUpciDjFkcHCo4OAYJaAdO3gBb+Du0IpIOrajk/QEHsHBA3gCQaj3sD54j5cDGh0nOHDS4AwB3QNMdPkLDjzdve1h/z7M4qUc78K3cFRIzSBk5EkaEWoqKOM61WJ6syXXGCiruGyEz4+UrdNh61xtNkZMPFXIZRNqS3ljfeEJQZkEWCnrFM7bkpcyeZkFHvHnur2MWL+K5tEPR/4kDg=="),("item","You","Varnish",1,0)),
("item",12,259,3,23,"You have obtained Necklace of Anguish Chain.",("eJyNkLFOwzAQhi+WVdyoqhwrQ8p0STxkYOjQISzIQR7SCXVjLRMrTAwMdiUgGZCSjkyIJ+gjVKIPgHgAVFDZeQTcSmwg8Q93/93333IGAMFpBgpIBwGNGyIGQDzoIxhmgG45V66oFVDuOvW2KSQ7slKLTQpnbxcH0RW/7c3z4XKwnkw35acxi4/TkFYBAU4KTypLGgyVodCwhNZY8YCUlk0IjhOaPcpa4LGeMcGsD7JsZUAc4bGPery3vAlle6S7J81UFF+xuq6FvESl3WWsWQuGP1VzyeyA+LJEmrEg0VYz1kplSitSABkI7fEUClkBdMHFmsxYIWs+fElGsI7eH8q7fRo/J/e9vIOFPn895P1k1O7+84u8P/b/Vv5jvgG+3kB+","eJyNkLFKA0EQhmfXRTdHCHtHitNqbrNFCosTUqSSPdliU0k6S7Wy1dpiN2K4K4S7lFbiE+QRUuQBgg8gKrH3EdwE7BT8ipn55x+GYRwAQmACGihDQBdEygEogQ6C4w7Yxhc6BL0EJkJmsJlCunWWer7egcvX68N0KKbt2TBf7L+Nz9f207n5x1kXypiCgIIo7WmNQjsWpGQVliKm1vMxxRGy/pOqKJ7oCU84iYDZRsU0OCKL0Ni9xX1XNcemdVpfJMVXpm+rRN2gNiPJMsMbcOK5nCnuWzRSNmzjsTTecN4o7bhPeuHoODFE9ICoEoAAVbbuO5+oSuQrOYBF+v5opwcsu5MP7XwXC3P1ciQ6ctBs//ML5I/+v8l/im9UaD2Y"),("item","You","Necklace of Anguish Chain",1,0)),
)

class Bundle06342ReplayTests(unittest.TestCase):
    def test_verified_rewards_through_configured_pipeline(self):
        for kind,h,w,top,left,line,pair,expected in SAMPLES:
            with self.subTest(line=line):
                row=np.zeros((16,345,3),np.uint8)
                low={'xp':235,'adena':180,'item':230}[kind]
                def colour(t):
                    return {'xp':(t,0,t),'adena':(t,t,0),'item':(0,t,0)}[kind]
                for packed,t in zip(pair,(low,255)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)
                    row[top:top+h,left:left+w][mask]=colour(t)
                self.assertEqual(recognise(row,kind),line)
                self.assertEqual(parse(line),expected)
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified reward')):
                    results=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(results),1)
                self.assertEqual(results[0][0],'template_line')
                self.assertEqual(parse(results[0][1]),expected)
                altered=row.copy()
                y,x=np.argwhere(altered[:,:,1 if kind=='item' else 0]==255)[0]
                altered[y,x]=colour(low)
                self.assertIsNone(recognise(altered,kind))
                self.assertIsNone(recognise(row[:,25:],kind))
                self.assertIsNone(recognise(row,'xp' if kind!='xp' else 'adena'))
                altered=row.copy();altered[0,100]=colour(255)
                self.assertIsNone(recognise(altered,kind))
                if h==12:self.assertIsNone(recognise(row[:top+h-1],kind))
