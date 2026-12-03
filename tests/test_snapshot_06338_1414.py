"""Foreground-only witnesses from 0.63.38 snapshot at 14:14 UTC."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS
from verified_rewards_06330 import recognise

SAMPLES=(
('xp',12,201,'You have acquired 187 XP and 6 SP.',(
'eJx1jzFOw0AQRWcnE3kkImtiIYRoGG1cUBophTsm1hab0lfgBLR0GylR7NK5AhfgCDkC4gQcgZYOCwFFpLzq6b/qJwCFHxjQZQ+YjWrXWe0BBH5xbmubYhRVFpyFi7yp8tlz0e5To6mV+vUTiHfOkyWCRL2qabK6w8BXSCtuUdcK0YcBVZ6MzfnA8Ajbu828vHXl3Mcv4aB5TYMnnR6bS+uFXcFDaR15nQrFAQWTFhq6I/QUDxBQgCKWMQGspHrzS/hY3r+ss5vJfizwvrAq1/T34v/OKXwu0OnwDVyXKI4=',
'eJx1jzFOw0AQRf8uEzyCKJpYCCEaRosLSiOlcMck2mJT+gqcgJZuIwJySnMFLsARfATEbeiwEFBEyqu+/mv+z4DiB4Z3xR2KMdpF0QRA8ItzW9uUY1BlwTSezqyeTR/L9imvNLfSvD+A+NkFskzItFM1zVZ3PvK5pyW3XteKFGLvVWpjcyEy7rG92cz1ylXzkL6EI04a6gPpZFid2U7YldxX1lHQiVDqvfispcZuQEfpFdELKPkqZWAp9UdYYFjcvq2PL49eRoPP63Gm5r8X/3f24UOC9otvg34ncQ==')),
('item',9,135,'You have obtained Coal.',(
'eJxrYGBQYACCJgYHBibGAwwCHQxAFgMDIwuQYAESCgpHHDY8UWZIuleoI1EhwCbj6ODRKKDAyKAiIOTCIaDAxNLIEcik4KnEorFApZNJwcGJk0lgEYvLhBqOQCdP4ScODS2TWBRdOCYyNAgs6pikwtHIyKXCwdIhqGTAwOQoqOIgCDTKU8DggpIJwwOJh7M82qUYD7ZNAgB/ISEi',
'eJxrYGBQYACCJgYHBibGAwwCHQxAFgMDIwuQYGEByR5x2PCAmSHpXqGOhIUAm4yjA0ejgAIjA4uAkAuHgAIDSyNHIJOCpwKLxgKVTiYFBydOJoFFLC4NNRyBTp7CTxwaWiaxKLpwTGRoEFjUMUmFo5GRS4WDoUNQyYCBwVFQxUEQaJSngMEFJROGAxIPZ3m0STEebJsEABd9H+M=')),
('adena',9,153,'You have earned 89 Adena.',(
'eJxrY2BQYIAAFnYZRoYGBgYlBgYBqBATSyTjAQcGBikZF24+pwI+mdJ2fiYNh4WP+/lYJZVYHCal8DQqqfk0LlEInKzi0MgRyKRwUonFcaKQikORgEunkMKBFo1GYZX5zM88Oj8puPywc/kprOAk4tAp2MHIpOLSKKDEIKjk0CmgOCnBpeMYw0EhpYQOQRaBQAOXToGCC0omiQ9sMgXlbNhlONT7lUwaAOHmKcA=',
'eJxrYmBQYIAAFnYZRoYGBgYlBgYBqBATSyDDAQcGBiEZF24+pwI+mdB2fiYNh4WPu/lYJZVYHCa58DQqqXg0tigECqk4NHIEMil4AoUnAjlFAiydQgoHWjQahVXmMz/z6Pyk4PLDzuWnsIKTiEOnYAcjk4pLo4ASg6CSQ6eA4iQFl44jDI1CSgkdgiwMgQounQIFF5RMEh/YZArK2bDLcKj3K5k0AAAdlSdd')),
('xp',12,201,'You have acquired 187 XP and 6 SP.',(
'eJx1jzFKA0EUht+8vLAPDOvsICI2PsYpLFdIsZ0vyxSTcq+QE6S1m0Akmy7rFbyAR8gRxBN4BFs7g2iKgF/18f/VlwEEfmBAUzxgcVC9Om88gIVfzGitK3cQEbY4iWdlW5eTR9dtciu5s83rpxA/GU+6I8i0laCStekx9pdIM+5Q5gLJx8GJXSon4yPDQtd3qyrcmFD59GU5StnQ4EnG+/ZCt5aN4yFoT17GltKAFrM4if0eekrPELECShhS3sHM1m9+Ch/T+5d5cT3aWCB4v9W6lPxXccw5hf876HT4BnTDKjQ=',
'eJx1jzFKA1EQhueNE3bAsEwWEbFxeG5huUKK7Zwsr3gp9wqewNZuApFsyvUKXsAj7BHEk9jaGUQtAn7Vx/9VvwMofMOAobjD4qB2UbQRQOCHELa2qQ6iygLzdFp2TTl/rPqdd+q9tK8fQPwUIpkTOO1VTd3aAROfI624R10r5JhGVHkwthATwz1sbzYLvQr1IuZP4aRlS2MknU3dme2FQ8VjbQNFnQnlEQVdK03DBAPlZ0goQBnr7A4rad7iEqbl7cu6uDzZHQq8X1tTqv+++LtzDP8X6Hj4An+YKOc=')),
('adena',9,155,'You have earned 97 Adena.',(
'eJxrY2BQYIAAFnb5Bgcgh6OBgQUqxNAoICAD5DAufOKw4Yk6w8OjEQUfFFmY2vt0LERSOgSZPCcYsXTMVGJRaAgUVnFo5AhkUjipxOI4UUjFoUVBUMmlw0CRS8HlpPqBn5OUajr4W5if+E80YlF04Zgo0SCg5OIhyMDI4NLJpOLQ5tkopCzBzHKis0mBJYEh0MClU6Dig5JJ4gObSkE5G3YOJs7HJ3oVAH38LFc=',
'eJxrYGBQYIAAFnb5Bgcgh6OBgQUqxNAoIMAD5DAqHnHY8ESd4eHRiIIPiixM7X06FiIpHYJMnhOMWDomKrEoNAQKqTg0cgQyKZxUYnGcCOS0KDAquXQIKHIpuJxUP/BzklJNB38L8xP/iUYsii4cEyUaBJRcPAQZGBlcOplUHNo8GoWUBZhZPDqZFFgUGAIVXDoFCi4omSQ+sMkUlDNh52DiXHyiVwEA3VApjw==')),
('adena',9,152,'You have earned 88 Adena.',(
'eJxrY2BQYIAAFnYZJkYg7YIkxLGIHSSUUSigY8l5wKIwTMaGYxErv0xEgcZJASWWyQopnIJGKbwmrIJGLhwCrQJKPJMUXCQFlVzYZTgmKrlIgIRSJj+oOSlo58K5iH+incsJkJBLEoNDp6CCC8cijokKLh0CJw2UXJIZEmYKGrhwLhMINHCZKVDwQckk8YFNpaCcDbuMgL+cSyUA9ZMlJw==',
'eJxrYmBQYIAAFnYZJkYg7YIkxLGIGSTkUSigY8l5wKIwTMaGYxErv0xEgcZJASWWSQounIJGLrwGrECSQ6AVIiQpqOTCLsMwUclFAiSUMvlBzUlBOxeORfwT7VxOgIRckhgcOgUVgEIcExVcOgROIgsxBCq4dAoUXFAySXxgkykoZ8MuI+Ar55IJAKqXI9E=')),
)

class Snapshot1414Tests(unittest.TestCase):
    def test_exact_witnesses_and_full_pipeline(self):
        for kind,h,w,line,pair in SAMPLES:
            with self.subTest(line=line,pair=pair[0][:20]):
                row=np.zeros((19,345,3),np.uint8)
                low={'xp':235,'adena':180,'item':230}[kind]
                def colour(t):
                    return (t,0,t) if kind=='xp' else (t,t,0) if kind=='adena' else (0,t,0)
                for packed,t in zip(pair,(low,255)):
                    mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)
                    row[5:5+h,23:23+w][mask]=colour(t)
                self.assertEqual(recognise(row,kind),line)
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified reward')):
                    results=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(results),1)
                self.assertEqual(results[0][0],'template_line')
                self.assertEqual(parse(results[0][1]),parse(line))
                changed=row.copy()
                y,x=np.argwhere(changed[:,:,1 if kind=='item' else 0]==255)[0]
                changed[y,x]=colour(low)
                self.assertIsNone(recognise(changed,kind))
                self.assertIsNone(recognise(row[:,25:],kind))
                changed=row.copy();changed[0,100]=colour(255)
                self.assertIsNone(recognise(changed,kind))
                self.assertIsNone(recognise(row,'shot'))
