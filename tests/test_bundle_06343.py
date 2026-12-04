"""Exact foreground-only replays for the 0.63.43 09:28 UTC bundle."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS
from verified_rewards_06330 import recognise

SAMPLES=(
("item",9,157,3,23,"You have obtained Iron Ore.",("eJxrYGBQYACCJgYHBiZ2IMOCgUmBgREkxCIAJASABBMQ87hw8zkZsOk+FzrY3tBlmKAgkhAgpODCweDAycIykYmFxcGjkamhkSOQScFTiUVjgUqnkIKSoguHiAuHU4egkOMHRVdOFf+JjIJcCg6LHziJOHQKcDByaXQqOXRwdAQyMQowMSqxePQwMExw8RRgcXBh6eDwYBQwuKBkwvBA4uEsj3YpdoUjDhaOJwDCeyLv","eJxrYGBQYACCJgYHBiZ2IEOCgUmBgREkxCIAJASABBMQ87hw8zEYsOk+FzrY3NBlmKAgkhDApODCweDAyMIykYmFxYGjkamhkSOQScFTgUVjgUonk4KSoguHiAOHU4egEOMHRVdOFf+JjIJcCg6LHziJOHQKcDByaXQqOXRwdAQyMQowMSixePQALXTxFGBxcGHo4PBgFDC4oGTCcEDi4SyPNil2hSMOEo4dADjTINU=")),
("item",9,157,4,23,"You have obtained Iron Ore.",("eJxrYGBQYACCJgYHBiZ2IMOCgUmBgREkxCIAJASABJMAAxOPCzefkwGb7nOhg+0NXYYJCiIJAUIKLhwMDpwsLBOZWFgcPBqZGho5ApkUPJVYNBaodAopKCm6cIi4cDh1CAo5flB05VTxn8goyKXgsPiBk4hDpwAHI5dGp5JDB0dHIBOjABOjEotHDwPDBBdPARYHF5YODg9GAYMLSiYMDyQezvJol2JXOOJg4XgCAMOPIvE=","eJxrYGBQYACCJgYHBiZ2IEOCgUmBgREkxCIAJASABBMQ87hw8zEYsOk+FzrY3NBlmKAgkhDApODCweDAyMIykYmFxYGjkamhkSOQScFTgUVjgUonk4KSoguHiAOHU4egEOMHRVdOFf+JjIJcCg6LHziJOHQKcDByaXQqOXRwdAQyMQowMSixePQALXTxFGBxcGHo4PBgFDC4oGTCcEDi4SyPNil2hSMOEo4dADjTINU=")),
("shot",12,139,4,24,"Use Spiritshot: No Grade.",("eJxrYWCQYWJpUGBo4HFgkGFgaBBoYOBgYBBgYRBg7ACzmAQPMzKdDJ+zIX2CIg8To5+chJODgIKjkosgkxOrgoODgoJDh4cCY8cSjyYVDYaWFo4nLJ2MHM8PsIp08rm0MghN2MnSMtFOkamBYdFEBY0JC5iEBBQmCqmwMDgwsAipsAqoKLixMAkpuTAaFDyweOSSriSRwuHMYOPs1q7AALSeAQ0woQsAzUEGABD0Iz8=","eJxrYWCQYWJpUGBo4HBgkGFgaBBoYOBgYBBgYRBg7ACzmAQPMzKdDJ+zIX2CIg8Dox+XhJODgIKjkosggxOrAoODgoJDh4cCY8cSjyYVDYaWFo4nLJ2MHMcPMIp08ri0MghN2MnSMtFOkamBYdFEBY0JC5iEBBQmCqkwMDgwsAipsAqwKLgxMAkpuTAaJBywWOSSpiSRwuHMIOHs1qbAALSeAQ0woQsAzUEGAJaRIf8=")),
)

class Bundle06343ReplayTests(unittest.TestCase):
    def test_verified_items_and_consumable_through_configured_pipeline(self):
        for kind,h,w,top,left,line,pair in SAMPLES:
            with self.subTest(kind=kind,top=top):
                row=np.zeros((16,345,3),np.uint8)
                def colour(t):return (0,t,0) if kind=='item' else (0,170,t)
                for packed,t in zip(pair,(230,255)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)
                    row[top:top+h,left:left+w][mask]=colour(t)
                self.assertEqual(recognise(row,kind),line)
                expected=parse(line)
                self.assertEqual(expected[:2],('item' if kind=='item' else 'consumable','You'))
                self.assertEqual(expected[3:],(1,0))
                if kind=='item':self.assertEqual(expected[2],'Iron Ore')
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified reward')):
                    results=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(results),1)
                self.assertEqual(results[0][0],'template_line')
                self.assertEqual(parse(results[0][1]),expected)
                altered=row.copy()
                y,x=np.argwhere(altered[:,:,1 if kind=='item' else 2]==255)[0]
                altered[y,x]=colour(230)
                self.assertIsNone(recognise(altered,kind))
                self.assertIsNone(recognise(row[:,25:],kind))
                self.assertIsNone(recognise(row,'xp'))
                altered=row.copy();altered[0,100]=colour(255)
                self.assertIsNone(recognise(altered,kind))
                if kind=='shot':
                    self.assertIsNone(recognise(row[:-1],kind))
                    altered=row.copy();altered[-1,left+33]=colour(255)
                    self.assertIsNone(recognise(altered,kind))
