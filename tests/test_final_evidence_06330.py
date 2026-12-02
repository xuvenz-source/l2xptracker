"""Training replay of visually annotated 0.63.30 review rows.

Only paired foreground bits, not backgrounds, screenshots or chat history.
"""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from small_reward import recognise_adena16,recognise_xp16
from shared_consumable import recognise_d_grade,_blue_layout,_verified_d_grade_pair
from tracker import configured_ocr_rows

SAMPLES=(
(1, 'adena', (128,), 5, 23, 9, 169, 'eNprY2BQYACCJgYHBiZGdj5GhgYGBiUGBgGQoCMQMzI3eDQecGBgkJJz4eZzKuCzfS50uL3BQcVh4eNuPlZJJRaHSSk8kx08hdUcFIQdAierODRzBDIpnFRi0ViQ0imkICDwwAVIHWjRaBRWmc8kEjjJ5acAh0SHnctPYQUnEYdOwQ5GLo1OJYcOFgkXQSWHTgHFSQkuHccYTpr4TDRwYZJQEwg0cOkUqPigZJP4wObzPI9+Ofb+Pg71fiWbBgDPbDHU', 'eNprYmBQYACCJgYHBiZGdj5GhgYGBiUGBgGQoCMQMzI3eDQecGBgEJJx4eZzKuDTfS50uL3BQcVh4eNuPlZJJRaHSS48Ex08hVUcFIQdAoFUI0cgk8JJJRaNBSqdQgoCAg9cgJRDi0ajsMp8JpHASS4/BTgEOuxcfgorOIk4dAp2MHJpdCo5dLBIuAgqOXQKKE5KcOk4wnBSxWWigguThBJDoIJLp0DBBSWTxAcWH2d59Mux9/dxqPUrmTQAACHVL7c='),
(2, 'xp', (360, 15), 4, 23, 12, 207, 'eNp1j7FKA0EURe97O5BnCDK7iIgsMpmsfYQUlhMcJCntLPwJOwuLt2IxCxbZP5DoB/gJFoKtn7BgPsRFFIvgqQ73VkcBh28EnNUP2O1Vz7qyS0DADwYJsgKI7lEDb+FlM0H33h4f3ABx6Af7RyTE47CorSM48guxo8tURvKGSzZzuWC3dFj42LJDba1yTAaU2K5N1Fuzis1kE3aG7vq1aqwYXJlxlBaau6aIosVeWKMpnBU8ikm5n8JTUWkOBle9hb5jbqcffoZudvK0HBxm2QhCz+f6qad3vyl/UVvofwdtLV9X7C4L', 'eNp1j7FKA0EURe+bHcwzSJhdRES2eBnXPkKKlBMcJCnT+TEWb8ViFiyyfyDRD/ATUgi2fsKC+ZAsolgET3W5t7lHAcE3DJPVTxj1UW+6sktAwA8WCbwGiB5RA+/hbZeh+2ivzmdAHPrB2YiYzDhw7YQg5Bfs+C5xJG9NaeycV0aWgoWPrRHUzqmJyYKScRsb9d6uY3O5C8dDWW2rxrFFaceRW2guTRFZi9OwQVOIYzwzUu4n8FRUmvf3TNWn0HvM3eTTT7GdXr8sjy6y7ARMr7f6pbOHX5U/qQP0v4EOmj1RoCy8'),
(3, 'xp', (360, 15), 4, 23, 12, 207, 'eNp1j7FKA0EURe97O5BnEJldREQWeZmsfYQUlhMcZFPaWfgTdhYWs2IxCxbZP5DoB/gJFoKtn7BgPiRBFIvgqQ73VicCim8EnDWP2NtoPO/LPgEePxgkyAIgekADvPvX1Rj9R3dyeAuEoRscHJMQj3zdWCUouVqsXKUykDNcspnJJetcUbvQsaKxNnJIBpTYLk2Id2YR2vHK7wz15q1qrRhcm1GQDjHXtggSi32/RFuoFTyJSbmbwFFRxRwMrjbmVTGzk083RT89fZ4PjrJsF0IvF/Ernt3/pvxFbRH/O2hrWQNh3C4n', 'eNp1jzFKA0EYhd8/O+hvkDC7iATZ4s+49hFSpJzgIElp5zXsLf4Vi1mwyN5AogfwCAE9gEdYMAdxCYpF8Kse7zXvU0Cwg2Gy+gnDPupVV3YJCPjBIoFXANEjauAjvG0zdO/txWgGxIE/PB0SkxkHrp0QhPyCHd+mUSRvTWnsnG+MLAULH1sjqJ1TE5MFJePWNuq9XcXmfBuOBnK3qRrHFqUdR26huTRFZC1OwhpNIY7xzEi5n8BTUWne3zNVn0LvMXeTTz/FZnr5sjw4y7JjML1e65fOHn5V/qT20P8G2mu+AW/kLOg='),
(4, 'adena', (128,), 5, 23, 9, 169, 'eNprY2BQYACCJgYHBiZGdj5GhgYGBiUGBgGQoCMQMzI3nGg84MDAICXnws3nVMBv+1zocHuDg4rDwsfdfKySSiwOk1J4Jjt4Cqs5KAg7BE5WcWjkCGRSOKnEorEgpVNIQUDggQuQOtCi0SisMp9JJHCSy08BDokZdi4/hRWcRBw6BTsYuTQ6lRw6WCRcBJUcOgUUJyW4dBxjOKniMtHAhUlCTSDQwKVToOKCkkniA5uP8zz65dj7+zjU+5VMGgAalzIZ', 'eNprYmBQYACCJgYHBiZGdj5GhgYGBiUGBgGQoCMQMzI3eDQecGBgEJJx4eZzKuDTfS50uL3BQcVh4eNuPlZJJRaHSSk8Ex08hVUcFIQZAoVUHBo5ApkUTiqxaCxI6RRSEBB4wAKkDrRoNAqrzGcSCZzk8lOAQ6DDzuWnsIKTiEOnYAcjl0ankkMHi4SLoJJDp4DiJAWXjiMMJ1VcJiq4MEkoMQQquHQKFFxQMkl8YPFxlke/HHt/H4d6v5JJAwA3LC/X'),
(5, 'xp', (360, 15), 5, 23, 12, 207, 'eNp1j7FKA0EURe97O5BnCDK7iIgsMpmsfYQUlhMcZFPaWfgTdhYWb8ViFiyyfyDRD/ATLARbP2HBfIhBFIvgqQ73VkcBh28EnDUP2N2onvVln4CAHwwSZAkQ3aMB3sLLeoL+vTs+uAHi0A/2j0iIx6FurCM48rXY0WUqI3nDJZu5XLBbeNQ+duzQWKsckwEltisT9dYsYztZh52hu36tWisGV2YcpYPmri2iaLEXVmgLZwWPYlLup/BUVJqDwdXGgnOY2+mHn6GfnTwtBodZNoLQ87l+6undb8pf1Bb630Fbyxdm4C4t', 'eNp1jzFKA0EYhd//76C/QcLsIhJki8m49hFSpJzgIEmZzsNY/CsWs2CRvYFED+ARAnoAj7BgDuIiEYvgVz3ea96ngMMPAs7qJwz7qDdd2SUgYI9BgqwBokfUwEd422Xo3tur0QyIA398PiQhHgeprSM48guxcpdGkbzhks1cVuyWDgsfW3aorVWOyYAS242Jem/WsbnchZOBW22rxopBacZRWmjumiKKFmdhg6ZwVvAsSLmfwFNRad7f46pPofeY28mnn2I7vX5ZHl1k2SmEXm/1S2cPvyp/UgfofwMdNN9bRCzI'),
(6, 'adena', (163,), 5, 23, 9, 170, 'eNprY2BQYACCJgYHBiZG5nkMDQ4MDIIMDBwgQYUGINF4kMGhQICBga19ItPhCXOY+yuPbHj4QKBBQMSmMPHAYhWHDiGfxkkZnEopJ1jsJFgljVw4BFoFlHgmKTh1sXlMVGLkOMyk4jGRjUXRhWOmyg+BRT2T1E80OAk4/BR+4tPIEcik4qbAorFIpZNJQaBFQMmlUUjBWeVAp2AP4ySPTqWEDhYjHoFAA5eZAhUflEwSH1h8nuXRL8fePo9F+PhEOQcATbc2UQ==', 'eNprYmBQYACCJgYHBiZG5j6GBgcGBkEGBg6QoEIDkGg8yOBQIMDAwNIuyHR4whzm7sojGx4+EGgQELEpTDywWMWhQ8incZIGp5JLB4udBKugkguHQKuAEsskBacuJo+JSowcBxlUPCaysSi6cMxU+SGwqGeS+okGJwGHn8JPfBo5AplU3BRYNBapdDIpCLQIKLk0Cik4qzh0CnYwTvLoVHLoYDHiYQhUcOkUKLigZJL4wOLjLI9+OfZ2ORbh4xOlHABzejNt'),
(7, 'shot', None, 5, 24, 9, 129, 'eNprYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAS3twlMYOFgVPJQYmnhUHBQUHDo8FBi7AhUEVR0YBFQniCkwqI8n0FEY+KJCQuYuCd4eAo/EtBg4BLxEPEIYGTgUHHpZGQQYGAQUuFS8HBoYRJScmk0KHhgYXDJUuCwQgXDR14pmQYAebseOw==', 'eNprYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAQ3twlMYOFgUPJQYmjhUHBQUHDo8FBg7AhUEVR0YBFQniCkwqI8n4FFY2LHhAVM3BM8PIUfCWgwcIl4iHgEMDJwqLh0MjIIMDAwqXApcDi0MAkpuTAaJBywMLhkKHBYoYIhkVdKogEATAUcRA=='),
)

def rows():
    for i,kind,value,y,x,h,w,lo,hi in SAMPLES:
        row=np.zeros((17,345,3),np.uint8)
        thresholds={'xp':(235,245),'adena':(180,195),'shot':(230,250)}[kind]
        for t,packed in zip(thresholds,(lo,hi)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)
            # Use full-brightness foreground for the high mask so the
            # reconstructed row also meets the calibrated colour grouping.
            level=255 if t==thresholds[1] else t
            colour={'xp':(level,0,level),'adena':(level,level,0),'shot':(0,170,level)}[kind]
            row[y:y+h,x:x+w][mask]=colour
        yield i,kind,value,row

class FinalEvidence06330(unittest.TestCase):
    def test_exact_pairs_and_pipeline(self):
        for i,kind,value,row in rows():
            with self.subTest(row=i):
                if kind=='shot':
                    self.assertTrue(_verified_d_grade_pair(*_blue_layout(row)))
                    self.assertEqual(recognise_d_grade(row),'Use Soulshot: D Grade.')
                    line='Use Soulshot: D Grade.'
                else:
                    exact=recognise_xp16 if kind=='xp' else recognise_adena16
                    self.assertEqual(exact(row),value)
                    line=f'You have acquired {value[0]} XP and {value[1]} SP.' if kind=='xp' else f'You have earned {value[0]} Adena.'
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified native row')):
                    self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',line)])

    def test_exact_pairs_reject_clipping_and_mutation(self):
        for i,kind,value,row in rows():
            with self.subTest(row=i):
                if kind=='shot':
                    def exact(r):
                        layout=_blue_layout(r)
                        return bool(layout and _verified_d_grade_pair(*layout))
                else:exact=recognise_xp16 if kind=='xp' else recognise_adena16
                clipped=row[:,25:]
                self.assertFalse(exact(clipped))
                changed=row.copy()
                ys,xs=np.where(changed[:,130:151,1 if kind=='adena' else 2]>0)
                y,x=ys[0],xs[0]+130
                changed[y,x]=0
                self.assertFalse(exact(changed))
                edged=row.copy();edged[0,100]=row[np.where(row[:,:,1 if kind=='adena' else 2]>0)[0][0],np.where(row[:,:,1 if kind=='adena' else 2]>0)[1][0]]
                self.assertFalse(exact(edged))
