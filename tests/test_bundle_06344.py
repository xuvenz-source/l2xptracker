"""Foreground-only replays of five withheld rows from 0.63.44 11:09 UTC."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS
from verified_rewards_06330 import recognise

SAMPLES=(
("item",9,260,4,23,"You have obtained Necklace of Wisdom Chain.",("eJwljD9KA0EUxl8ew2YIAd9uIUsQeTtMsYXFChbayLKEOJrKHMEbpLOwmEkUJ/EP2ZSSIvEStoIX8AjmCp7A2fiaj/f7Pn4WgCHcBErAiIFteFIUDW0TlCLgppfNim8AZUgEtaOuKY7p6Ex+ph+rYXQosql+7RbRrdbj7VNB+wdDtDVyiWBYe+KRQElgExwZFN61KMAHUmLJ1RxNrYQ27NjTOhMTnXuK0Th5jcqci3yjZ798dTeVyz3XAXGhqiCI/wV9hGquzCIIZF6zpTX1OzuBMg5q1AMAo7RHHgBeEkDSei7fhbcu0TMqvtUJ/KTbN/PYE9mXeumeRpzejzfet+OeWfwBcFo7/g==","eJwljz9KQ0EQh+cNS7IE0XkWEoLFuGzxCosnWFjJEkLcJJW5gZ7A0sJiN1HZ+I+YUiwSL2HrEbxCruAJnE2mGeb3Gz74AgCDzAQcoGLgIEcbVU6bBE5JnHudv/gaUMtGMJs05uaEjs/gp/39OWrsqqOpfdupG7dsb9bPNR0cjjCUyA4FYBPxWKEmCIhjj5BiQRI+kFEL6D6hnxtlNUcOtCzUxFaJSvRRX6Jx56pa2dkfD++merEXWwAXpiuAcgvooQDMFlC9ZwD1WhuA8RFKtH1RMDYh9wEHJArFi/uCFOK+nVH9a05FYf3hHzuiYF5FgeH+apVSs+z4+T8fITkI")),
("adena",9,171,4,23,"You have obtained 147 Adena.",("eJxrY2BQYACCJgYHBiZGhvkNDkAuRwMDC0hQwAFIODwwEJABchkXHnHY8ESd4dG9Qh2LChYuFqb2Ph0LkZQOQSbPCUa+jCo+ExmaHBoCJ6s4NHIEMimcVGLRWJDSKaQg0KEgqOTSYaDIpeByUv1Aq0jKRDsXJvkW5if+E41YFF04Jko0CCzqmKTC0eCgyODSyaTi0ObZKKQswawyUcjloAAHS4JAoIFLp0DBBSWTxAcWH2d59MuxN3QwcT4+0asAAEYUM9w=","eJxrYGBQYACCJgYHBiZGhvkNDkAuRwMDC0hQwAFIODwwEOABchkVjzhseKLO8OheoY5FBQsXC1N7n46FSEqHIJOngJEro4rHRIYmh4ZAIRWHRo5AJgVPJRaNBSqdQgoCHQqMSi4dAopcCi4n1Q+0iqRMtHNhkm9hfuI/0YhF0YVjokSDwKKOSSocDQ6KDC6dTCoObR6NQsoCzCoThVwaBThYEhgCFVw6BQouKJkkPrD4OMujX469oYOJc/GJXgUAB5YwoA==")),
("shot",9,129,4,24,"Use Soulshot: D Grade.",("eJxrYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAS3twlMYOFgVPJQYmnhUHBQUHDo8FBg7AhUEVR0YBFQniCkwqI8n0FEY+KJCQuYuCd4eAo/EtBg4BLxEPEIYGTgUHHpZGQQYGAQUuFS8HBoYRJScmE0KHhgYXDJUuCwQgXDR14pmQYAcBsduQ==","eJxrYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwMAQ3tQlMYOFgUPJQYmjhUHBQUHDo8FBg7AhUEVR0YBFQniCkwqIsz8CiMbFjwgIm7gkensKPBDQYuEQ8RDwCGBk4VFw6GRmA5jCpcClwOLQwCSm5MBokHLAwuGQocFihgiGRV0qiAQD4khtD")),
("item",9,273,4,23,"You have obtained Blue Diamond Necklace Gem.",("eJwVyDFLAzEYxvE3Idq0SsmFDsUp95LhHIS2+AHSM9R00voNCuLseONdKTS3XTqJS0X9ImIFx36EGwRXHd28PvAM/18OoKDZAgzQlgfIzD4LD7xxUgMggNjTuDmhGiDeF5gtsMYJB6DH9qibDg7PvuXbqpB2IKKPh+G8TvsjV78TGN4dEGRmzXhlpkKbAhlPJLJSnFJiOZic+YLPqJoiS550KVUWkPXaUWy9CGrBFuoSrVkmRaQ3tHe9tn8idhva0b56tu2rai7HP2qDKu2ZMuKkk5RovHh1hKB1M2S3PAkqFy4SSirrt1BqG5TlNxqWAZULdMSkqwzTvBSDHZ5D3f99dKuTlt/V2SSI7aTg958vF11Sf9n8H/fJSLc=","eJwViTFOwzAYhZ8tQ92CKsfqULHw18oQBqQUcQC3WCWdoDegC2fomFQVOFvDhFiKgIMUESTGHiFMrKxsJE960vu+lwKEOktY8JYHFrbBTEI2vgIMoBo1qst4CAwagi0has+afegOujbeP/3R7/eZdrEKPh+H82rcP0uqD4bh7R6MsKmAslNFNjNCRtoIr044ExL14zM54zQlET2HOadFQaLXDgbOqzUtxRKX5OwqygI65r3rB/enKNnwTujXL659tZ7r0S9tDI17NleSdaLcWK/eEsaMS2ZGhDIqKFVJoEiT81u0hSvgpCasCkOy4DF0kkKQzFW8M+fY9r+fkrujlt9Vi0mhykkmb75eL7qsKl36D93sREo=")),
("adena",9,169,4,23,"You have obtained 182 Adena.",("eJxrY2BQYACCJgYHBiZGdhlGhgYGBiUGBgGQoCMQMzK3ODMecGBgkJJz4ZZzKuC3fS90uL3BSaFh4eN+PlZJJRaHSSk8lx08hdUcFBc4BE5WcWjmCGRSOKnEorEgpVNIQaDAwQVIHWjRaBRWmc8kEnjJ5acAh0uCnctP4QVOIg6dgh2MXBqdSg4dLEoJgkoOnQKKsxJcZhxjOKniMtHAh0k4QSDQwGWmQMUHJZvEBzaf53n0y7G323Go9yvZNAAARGIzKQ==","eJxrY2BQYACCJgYHBiZGdhlGhgYGBiUGBgGQoCMQMzK3ODIecGBgkJJx4eZzKuDXfS50uL3BSaFh4eNuPlZJJRaHSSk8kx08hVUcFBc4BAKpRo5AJoWTSiwaC1I6hRQEChxcgNSBFo1GYZX5TCKBk1x+CnC4ONi5/BRWcBJx6BTsYOTS6FRy6GBRShBUcugUUJyU4NJxjOGkistEAxcmwQSGQAOXToGKD0omiQ9sPs7y6Jdjb7fjUO9XMmkAAI2tMP0=")),
)

class Bundle06344ReplayTests(unittest.TestCase):
    def test_verified_rewards_through_configured_pipeline(self):
        for kind,h,w,top,left,line,pair in SAMPLES:
            with self.subTest(line=line):
                row=np.zeros((17,345,3),np.uint8)
                def colour(t):
                    return (0,t,0) if kind=='item' else (t,t,0) if kind=='adena' else (0,170,t)
                low=180 if kind=='adena' else 230
                for packed,t in zip(pair,(low,255)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)
                    row[top:top+h,left:left+w][mask]=colour(t)
                self.assertEqual(recognise(row,kind),line)
                expected=parse(line)
                self.assertEqual(expected[:2],('consumable' if kind=='shot' else kind,'You'))
                self.assertEqual(expected[3:],(int(line.split()[-2]) if kind=='adena' else 1,0))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified reward')):
                    results=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(results),1)
                self.assertEqual(results[0][0],'template_line')
                self.assertEqual(parse(results[0][1]),expected)
                channel=1 if kind=='item' else 2 if kind=='shot' else 0
                y,x=np.argwhere(row[:,:,channel]==255)[0]
                changed=row.copy();changed[y,x]=colour(low)
                self.assertIsNone(recognise(changed,kind))
                self.assertIsNone(recognise(row[:,left+2:],kind))
                self.assertIsNone(recognise(row,'xp'))
                changed=row.copy();changed[0,100]=colour(255)
                self.assertIsNone(recognise(changed,kind))
