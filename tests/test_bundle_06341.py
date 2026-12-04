"""Replay visually verified 0.63.41 Iron Ore and 154 XP/6 SP foreground masks."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS
from verified_rewards_06330 import recognise

SAMPLES=(
('item',9,157,4,23,'You have obtained Iron Ore.', ('eJxrYGBQYACCJgYHBiZ2IMOGgUmBgREkxCIAJASABJMAAxOPCzefkwGb7nOhg+0NXYYJCiIJAUIKLpwKDp0sLBOZXFgcPBqZGho5ApkUPJVYNBaodAopKCm6cIi4cDh1CAp5flB05VTxn8goyKXgsPiBk4hDp2AHI5dGp5JDB0dHIBOjABOjEotHjwPDBBdPIRYHF5YODo9GAYMLSiYODyQezvJol2JXOOJg43gCAFs9JWU=', 'eJxrYGBQYACCJgYHBiZ2IMOCgUmBgREkxCIAJASABBMQ87hw8zkZsOk+FzrY3NBlmKAgkhDApODCweDAycIykYmFxYGjkamhkSOQScFTgUVjgUonk4KSoguHiAOHU4egEOMHRVdOFf+JjIJcCg6LHziJOHQKcDByaXQqOXRwdAQyMQowMSqxePQwMExw8RRgcXBh6eDwYBQwuKBkwvBA4uEsjzYpdoUjDhaOHQCFQCIE')),
('xp',12,201,4,23,'You have acquired 154 XP and 6 SP.', ('eJx1jzFKA1EQhmfGCTtgWCeLiNg4PrewXCHFli/LK17KvYK3sHsLCdk0wnoFL+AR4g3EE3gEWyFFgmiKgF/18f/VlwAMfhAgPOso26u/zGoHoPAL4gK7Yi9mojAOp3lT5ePHol2lBn2r9esXsCzRsU8Middm/ubN6p6CXBDPpCWbG0QXBjJFFY8uCDzA4q6b2DWWExe/VXib1zw4ttGmOfdrFSxkKH3PxCPlOJBSssJCv4Ge4zMEAuJIZUwJZlq9uyl8Tu9f5tnVyRMCw8etr3JLfxWHnGPkv4OPhx0nriiA', 'eJx1jzFKBEEQRX+VpVvgMvYOImJi2U5gOMIGa9a7dNAbzhU8gUfowRVmE2G8ghfwCOMNxNsIBg6iBgu+6PF/8n8GDN8omI5aTEYNp5OFBxx+INpQW45ipg7TeFiEupjelM19XlFo3OLlDqIP8BKyIMvWLFy8Wt1x1BOWpTZsa0PysWdz5DSQj4pbbK7amZ1TNfPpw6l8FgvpvRgNq+OwdUql9lXohGXfSerZcbbSYjegk/SEyGBJXKUMLF395ucY5tfP64OzvUeC4P1ynGn598XfnV30v0J2gy8lZScK')),
)

class Bundle06341ReplayTests(unittest.TestCase):
    def test_verified_personal_item_and_complete_xp_pipeline(self):
        for kind,h,w,top,left,line,pair in SAMPLES:
            with self.subTest(kind=kind):
                row=np.zeros((16,345,3),np.uint8)
                low=230 if kind=='item' else 235
                def colour(t):return (0,t,0) if kind=='item' else (t,0,t)
                for packed,t in zip(pair,(low,255)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)
                    row[top:top+h,left:left+w][mask]=colour(t)
                self.assertEqual(recognise(row,kind),line)
                expected=('item','You','Iron Ore',1,0) if kind=='item' else ('xp','You','XP / SP',154,6)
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
                self.assertIsNone(recognise(row,'adena'))
                altered=row.copy();altered[0,100]=colour(255)
                self.assertIsNone(recognise(altered,kind))
                if kind=='xp':
                    self.assertIsNone(recognise(row[:-1],kind))
