"""Foreground-only exact witnesses from the 0.63.40 03:38 UTC snapshot."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from verified_rewards_06330 import recognise
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS

SAMPLES=(
(9,183,4,"You have earned Orc's Necklace.",(
'eJxrY2BQYIAAFuYDjAw8DgyOQHYHA4MDVJiDw4GJQaKBoYmBgXHjE4eNT9QZHh6tKPigcOVLgaaMrUrB50a3jEYBlZnMCh6dkxUcFnMyBKUcOiHM08wRyKRwUonFcaKQikOjCxPDlE52gRRBJoFFLD6TavhnKqmfaGTqYG7U/MSn7mHHoujCMVGiQUDJxUOQiVeAoamIRcRjggNHygxBNcMGA5+OGWpMQgaMLGk8KpMNDgpUfFCySXxgUykoZ8N8xMaG43i/r5zNJwA4djcP',
'eJxrY2BQYIAAFuYDjAw8DgyOQHYHA4MDVJiDw4GJQaKBoYmBgXHhE4cNT9QZHh6NKPigcOVJgaaMpUrB40Y3j0YBlZnMCh6dkxUcFnMyBKUcOiHM08gRyKRwUonFcaKQikOjCxPDlE52gRRBJoFFLD6TavhnKqmfaGTqYG7U/MSn5mHHoujCMVGiQUDJxUOQiVeAocmIRcRjggNHygxBJcMGA5eOGUpMQgaMLGk8KhMNDgpUfFAySXxgkykoZ8N8xMKG43ifq5TNJwDjPzYc')),
(9,183,4,"You have earned Orc's Necklace.",(
'eJxrY2BQYIAAFuYDjAw8DgyOQHYHA4MDVJiDw4GJQaKBoYmBgXHhE4cNT9QZHh6NKPigcOVLgaaMrUrB50Y3j0YBlZnMCh6dkxUcFnMyBKUcOiHM08gRyKRwUonFcaKQikOjCxPDlE52gRRBJoFFLD6TavhnKqmfaGTqYG7U/MSn5mHHoujCMVGiQUDJxUOQiVeAoamIRcRjggNHygxBJcMGA5eOGUpMQgaMLGk8KpMNDgpUfFCySXxgkykoZ8N8xMaG43i/q5zNJwAFVzaT',
'eJxrYmBQYIAAFuYDjAw8DgyOQHYHA4MDVJiDw4GJQaKBoYmBgXHhEYcNT9QZHh6NKPigcOVJgaaMpUrB40Y3j0YBlZnMCh6dkxUcFnMyBKUc6hDmaeQIZFI4qcTiOFFIxaHRhYlhSie7QIogk8AiFp9JNfwzldRPNDJ1MDdqfuJT87BjUXThmCjRIKDk4iHIxCvA0GTEIuIxwYEjpUNQyZBBwaVjhhKTkAEjSxqPykSDgwIFF5RMEh/YZArK2TAfsbDhON7nKmXxCQCSHzTs')),
(12,193,4,"You have earned Werewolf's Fang.",(
'eJxrY2BQYIAAFoEOEOXewH6AgUGJgUEAKs7E4gKiVByYgKSUnAs3n1MBn0xoOz9TkMVyJfXpixuZu/lZJZVYHCal8DQqqfk0ahq5eap5CjE0qPg0cgQyKZxUYnGcKKTiMGWikmqQSCNDjZGKQ4tGo7DKfOZnHp2fFJT6J35ayeVQoHBSSMFJxKFTsIORScWlUUDiCEdjSKsCi4BLp4DipASXjmMMB4WUEjp4klkSXFImMHGoASUqLiiZJD6wqRSUs2Ez+CSnJOchx8KvZNPAgBUwYRdmYMYhzs4AAB2qM/g=',
'eJxrYmBQYIAAFoEGEOXWwH6AgUGJgUEAKs7E4gKiVByYgKSQjAs3n1MBn0xoOz9TkMVyJXXxxY3M3fyskkosDpNcOBqVVDwaNZXcPNU8hRgagGyOQCYFT6DcRCEVhymCSqpBIo0MNUYqDi0ajcIq85mfeXR+UlDqn/hpJZdDgcJJIQUnEYdOwQ5GJhWXRgEJoHkirQosAi6dAoqTFFw6jjA0Cik5dPAksTi4pExg4lACShRcUDJJfGCTKShnw2bwSU5JxkOOhVfJpoEBK2DCLszAiEOcnQEA5Z0wfQ==')),
(9,183,4,"You have earned Orc's Necklace.",(
'eJxrY2BQYIAAFuYDjAw8DgyOQHYHA4MDVJiDw4GJQaKBoYmBgXHhE4cPT9QZHh6NKPigcOdLgaaMrUrB50Y3j0YBlZnMCh6dkxUcFnMyBKUcOiHM08wRyKRwUonFcaKQikOjCxPDlE52gRRBJoFFLD6TavhnKqmfaGTqYG7U/MSn5mHHoujCMVGiQUDJxUOQiVeAoamIRcRjggNH2gxBNcMGA5+OGUpMQgaMLGk8KhMNDgpUfFCySXxgUykoZ8N8xMaG43i/q5zNJwA1Azb5',
'eJxrY2BQYIAAFuYDjAw8DgyOQHYHA4MDVJiDw4GJQaKBoYmBgXHhEYcNT9QZHh6NKPigEPKkQFPGUqXgcaObR6OAykwmBY/OSQoOizkZglIOdQjzNHIEMimcVGJxnCik4tDowsQwpZNdIEWQSWARi8+kGv6ZSuonGpk6mBs1P/GpedixKLpwTJRoEFBy8RBk4hVgaDJiEfGY4MCR0iGoZMhg4NIxQ4lJyICRJYVHZaLBQYGKC0omiQ9sMgXlbJiPWNhwHO9zlbL4BABNuzSE')),
(9,162,4,'You have obtained 58 Adena.',(
'eJxrY2BQYACCJgYHBib24wwNDgwMggwMHCAxhQYg0cikUCDAwMDWPpHp8IQ5zOcrj2x4+MChQ8SmMPHAYhWHDiGfxkkZnEopJ+RMWCWNXDgEWgWUeCYpOHWxeUxUYjjOpOIxkY1F0YVjrsoPgUU9k9RPNAgl/BR+4tPIEcik4qbAorFIpZNJgaVDyaVRSMHZ5ECnYQ/jpIyZSgkdzGoSgQYuMwUqPijZJD6w+TzPo1+OvZ1F+PhEOQcAL/81hg==',
'eJxrY2BQYACCJgYHBib24wwNDgwMggwMHCAxhQYg0cikUCDAwMDSLsh0eMIc5u7KIxsePnDoELEpTDywWMWhQ8incVIGp1JKh5wBq6CRC4dAq4ASzyQFpy42j4lKDMeZVDwmsrEounDMVPkhsKhnkvqJBiGFn8JPfBo5AplU3BRYNBapdDIpsHQouTQKKTirHOgU7GCc5NGplNDBpCQQqODSKVBxQckk8YHFx1ke/XLs7CzCxydKOQAAeQQy6Q==')),
(9,162,3,'You have obtained 58 Adena.',(
'eJxrY2BQYACCJgYHBib24wwNDgwMggwMHCAxhQYg0ciUUCDAwMDWPpHp8IQ5zOcrj3x4+MChQ8SmMPHAYhWHDiGfxkkZnEopJ+RMWCWNXDgEWgWUeCYpOHWxeUxUYjjOpOIxkY1F0YVjpsoPgUU9k9RPNAgl/BR+4tPIEcik4qbAorFIpZNJgaVDyaVRSMFZ5UCnYQ/jrIyZSgkdzGoSgQYuMwUqPijZJD6w+TzPo1+OvZ1F+PhEOQcAc1c1+g==',
'eJxrY2BQYACCJgYHBib24wwNDgwMggwMHCAxhQYg0cikUCDAwMDWLsh0eMIc5u7KIxsePnDoELEpTDywWMWhQ8incVIGp1LKCTkTVkklFw6BVgElnkkKTl1sHhOVGI4zqXhMZGJRdOGYqfJDYFHPJPUTDUIKP4Wf+DRyBDKpuCmwaCxS6WRSYOlQcmkUUnBWOdAp2MM4yaNTKaGDSYkh0MClU6DggpJJ4gObj7M8+uXY2VmEj0+UcgAAks4zIw==')),
)

class Snapshot0338Tests(unittest.TestCase):
    def test_exact_yellow_rewards_and_pipeline(self):
        for h,w,top,line,pair in SAMPLES:
            with self.subTest(line=line,pair=pair[0][:24]):
                row=np.zeros((16,345,3),np.uint8)
                for packed,t in zip(pair,(180,255)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)
                    row[top:top+h,23:23+w][mask]=(t,t,0)
                self.assertEqual(recognise(row,'adena'),line)
                expected=parse(line)
                if 'Adena' in line:
                    self.assertEqual(expected,('adena','You','Adena',58,0))
                else:
                    self.assertEqual(expected,('item','You',line.removeprefix('You have earned ').rstrip('.'),1,0))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified reward')):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                self.assertEqual(parse(result[0][1]),expected)
                altered=row.copy()
                y,x=np.argwhere(altered[:,:,0]==255)[0]
                altered[y,x]=(180,180,0)
                self.assertIsNone(recognise(altered,'adena'))
                self.assertIsNone(recognise(row[:,25:],'adena'))
                self.assertIsNone(recognise(row,'item'))
                altered=row.copy();altered[0,100]=(255,255,0)
                self.assertIsNone(recognise(altered,'adena'))
                if h==12:
                    altered=row.copy();altered[-1,208]=(255,255,0)
                    self.assertIsNone(recognise(altered,'adena'))
                    self.assertIsNone(recognise(row[:-1],'adena'))
