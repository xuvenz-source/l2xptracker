"""Foreground-only regression replay of four incomplete 0.63.40 rewards."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS
from verified_rewards_06330 import recognise

SAMPLES=(
('xp',12,208,4,'You have acquired 499 XP and 21 SP.',(
'eJyVzzFqAkEUBuB/hiE7AZFxSwlmmExhkSILFto9ySBOE/YIOcIewY16Aa/gRRYi2IonWETIFSx9qyQWqfyrB9+D9/4ZYHGJhsT7g0x4pILaRfgTsFSl9I3oypLOzOtIV8PsGCc9Mc3LQIfvSpMN/UfjFKyCj0JKlg2lvM9iliwrq7587Dg1zWcLpJ4MtagRP689y7NLfj7KLVaeQKJoJEgEFuNAEEGkFyHDd8IngvQRLPzbVTA2bzs3QD3I1jHpYtKCwv6FTvXT+LfLrdW/3CFnbb8ugw==',
'eJyVzzEOAUEUBuB/xoYtRCZbisRkTaFQ2ERB98Rks9M5giPsEaxwAVdwkVFpxQkEh1B6Q1CovOrlfXl5718CGs+KITGro8EtldQq7UfA4itpgsReEzI1mMR+nN1c3hLFvLJ02fuYtO0LlUbQEYwTUrKsKdEURG1YtohWxnFTzJdrJIYUNSmIqZ0NSzdtXPPqgK0hEMogVsI+d3ggrEiCCFJ8xy5gpXFg4d9egqkaHtMR/CjbuXobeRMRTj26nzvTd5Zvqp/6Qx6IuC1I')),
('xp',12,206,3,'You have acquired 260 XP and 10 SP.',(
'eJx1kLFKQ0EQRe/uG8gqEmcfgiIi6/KKlAZSaLcJS0g67Wz9BDsLi4kSWCGF7+Ef6I9I/AA/IfFL3EhECOQ0MzAX7r0jgMMvBrqYzKidV+nL5QfniTVGMWzW6QKaUFg9f5kVT6fx9XZBijvp5OaevLG7OppJFuO5DEHKz/DtdthxcpGn7KkBPVZj9khWGVQjGbguBgchNfvSmLp6SDiL7QuqvTJyqMy1roKjkY+1dphyR3xM5HFF2aY+gl3ZGFFQZd5cztvn8y/fw6LXfRu3jlvzvZzlfShLuaO/Jv+dNtHbDvkzG/wA9PotZg==',
'eJx1kLFKQ0EQRe/uG8xGQpz3SCEisi6vSGkgRew2YQlJp52lv2BvMVECK1jkBf9AP0SNH+An6J84iCIEPM1cmAtz7wjg8Y2DLRb36KqUsZy+sE784AyjVJ8tYAlFaTerTnF7lB4uP8hwPx9ejCi4chfJLdSMdhWjVG/x1bfZc/aJlxxoDbqp5xyQS+NQz2TiB5j0Yl7tydo19XXGceqOqAnGScu4c1tHT7OQGuux5L6ElCngjPRMs48Sd1V0mtFUqrzmHfPJexjieTh4nO8ctDYdzfI0lU+5ot8mf522sf8t9DNbfAGQ5CvJ')),
('adena',9,162,4,'You have obtained 2 Varnish.',(
'eJxrY2BQYACCJgYHBibmRhYGBgcFQQYGDpCYQgOQaDBIBJIcbO0TmQ5PmMN8vvLIh4cPWDj6tI8UH1is4tAh5NM4KYNTKeUEI5OCR6dCh0CrgBLPJAWnLjaPiUoMDSeMlDyUWBRdOGaq/BBY1DNJ/URDgkhKx8QTjRyBTCpuCiwai1Q6mRQMWAWVVLgUnFUOdBr2ME7ymKmU0CHBeOREJ1OnQMUHJZvEBzaf53n0y7EfUPik5K/kAAAvHTZj',
'eJxrY2BQYACCJgYHBibmRhYGBgcFQQYGDpCYQgOQaBBQBJIcLO2CTIcnzGE+XXlkw8MHLBx9WkeKDixWcegQ8mmclMGplNLByKTg0anQIdAqoMQzScGpi81johJDg4eRkocSi6ILx0yVHwKLeiapn2hwEEnpmHiikSOQScVNgUVjkUonk4IBq6CSCpeCs4pDp2AP4ySPTqWEDgmGIx6dTJ0CBReUTBIfWHyc5dEvx35A4ZKSv5IDABDVMtA=')),
('adena',9,168,4,'You have obtained 2 Iron Ore.',(
'eJxrY2BQYACCJgYHBibmhgcMDOwNDC5wQQYGJgYHBwYGDgeGjEoBHUvOAzbf53jzyTE4uNp8EMgq0DgpoMQyWSFtFpPHTCMGB5eUDgGNEwatAko8kxScutg8JioxNLg4AQU7BICCKZMfOHVZecxXYoQI/gAJuiQxOHUpeUxQYmYACWY0CJw0UPJJZkiZpeYxQ4mNwSWtg8PjoEDFByWbxAc2n+d59MuxH3hi08HeUQkAf2k0hw==',
'eJxrYmBQYACCJgYHBibmhgcMDOwNDC5wQQYGJgYHBwYGDgcGj0IBHUvOAxbf53jzyTE4uFpsEMgq0DgpoMQyWSFlFpPHTCUGB5eUDgGNEwKtAko8kxScutg8JioxNLg4AQU7QIIpkx84dRl5zFdiZAAL/gAJuiQxOHUpeUxQYoYINgicNAAJpkxS8pihxMYANJPD46BAxQUlk8QHNh9nefTLsR94YtHB3lEJAPTRMtA=')),
)

class Current06340ReplayTests(unittest.TestCase):
    def test_verified_xp_and_stacked_yellow_item_pipeline(self):
        for kind,h,w,top,line,pair in SAMPLES:
            with self.subTest(line=line):
                row=np.zeros((16,345,3),np.uint8)
                low=235 if kind=='xp' else 180
                def colour(t):return (t,0,t) if kind=='xp' else (t,t,0)
                for packed,t in zip(pair,(low,255)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)
                    row[top:top+h,23:23+w][mask]=colour(t)
                self.assertEqual(recognise(row,kind),line)
                expected=parse(line)
                if kind=='adena':
                    self.assertEqual(expected,('item','You',line.split('2 ',1)[1].rstrip('.'),2,0))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified reward')):
                    results=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(results),1)
                self.assertEqual(results[0][0],'template_line')
                self.assertEqual(parse(results[0][1]),expected)
                changed=row.copy()
                y,x=np.argwhere(changed[:,:,0]==255)[0]
                changed[y,x]=colour(low)
                self.assertIsNone(recognise(changed,kind))
                self.assertIsNone(recognise(row[:,25:],kind))
                self.assertIsNone(recognise(row,'item'))
                changed=row.copy();changed[0,100]=colour(255)
                self.assertIsNone(recognise(changed,kind))
