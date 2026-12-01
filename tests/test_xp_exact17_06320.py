"""Live 0.63.20 Small XP capture: verified digits, descender and conflicts."""
import base64
import unittest
import zlib
from unittest.mock import patch

import numpy as np
from chat_style import CUSTOM_COLOURS
from chat_native import colour_mask,parts
from tracker import configured_ocr_rows
from xp_exact17 import recognise,number,digits,verified


PAIRS=(
("eJzdkD9KBDEUxr9kgvsQlUyQZdhCYjaC5RYWW0nUFGPnMSy1s8wI4gYEnTnB4gk8whbCdp5hCw+wRzCFbDFRsPar3p/fe7zvAf9VBPDvMEBPqwVWqShO2UeGcg22SWTKjAPEluTih73v7u1zjNWyParuAL9tBsMDRixN9XWltCc4Qt1xwYdmUKJu8IhGZqh8kEZ0EPf2UhpQyQi2Dg5VyH2dz0rF1upM2ecW9rhZorNOS3aToeLQU4tQ6qg8BbXvXhGVloR5/gJmRP0ECj5qkdwjwsdEQro+yopdPnY7xcXo5OV2PpksEEb+em9azPIXbGZ+7eQKf0ez23r6AmZvKy0=","eJzdkD9KBDEUxr9kgj5El0yQZdgqxgiWW1hMJVEDznZewc7SI2QEcQOCzpxg8QQeYUFrz7CFB/AIppAtJgrW+1Xvz+893veATRUB/CcM0HW1xCoVxSn7yFCuwdaJTJlxgNiSXPyy9929fhZYvXVHVQ34HbM9HjFiaWqoK649wRGangs+NrxE0+IBrcxQeS+N6CHu7EwaUMkItgkOVch9nc9Lxb7UmbJPHexxe4neOi1xm6HiwFOHUOqoPAW1714QlZaERf4CGNE8goKPWiT3iPAxkZBuiLJijx+63eJicvJ8vZhOlwgTfzOqi3n+gvXMn51c4f9odttA3/BKKhI="),
("eJzVkD9KQ0EQxr/Zt8SNyGPfw0IkkHHZwiKFgZQWG1nC0y43SMp0OYDFRlDWRnnWFh5FO0uPEPACHsEFIUVWQez8qvnzm4+ZAf6VNCC/IgLcchjoORXVZfGYodJBbBJOmQ+A2mOpcluKq/nrhF7uzcXJBxD3fTk4FVqkqW09WRc1gkZrpZIDXxq0gkoSnKFHu+y7Fl3ZPLCHNkKjaREw/Oaua21ssbZX9rxv0EyLO7JNcCzWGarOYmUIZlzbWMEerzzV1rGmfFcpvGoPUOG2dipdT3WKOP2QwzYqOodyEnqdm9GC391sHgij+NZb7ujcdjPzYycT/R5Fttvf9QlruyqJ","eJzVkD9KQ0EQxr/ZDHEjEvY9LIIEHJctLFIYyAHWsMjTzhuY0u4dwGIjqGsjPGsLj6LYWHqEHMUFIUVWQez8qvnzm4+ZAf6VDMBfEQG+nUZ6yUV91XsqUPZQ60RyFiKgd4R1aUtpuXjv0+udPTtqgbQbhpOxMipPbeqZfTKIBp1jzZPAFp2iISkp0INtCQOHATePEmCsMmg6REy/uevGWNdbuWt3um/RnKsHck30glWB6nmqLMEe1y5VcIfLQLXzYqjclRF0N0KF+9rrfD3VOZL8Q4mbqOrv8Ukc9W9nl/LmLxaRMEsf43bLlLbrmR87hej3KIrd/q5PYfYpTg=="),
("eJzdkD9KBDEUxr9kgvsQXDJBlmELidkIlltYbCVZTTF2HsNSO8uMIG5A0JkTLJ7AI2whbOcZtvAAHsEUssVEwdqven9+7/G+B/xXEcC/wwA9q1bYpKI4Ze8ZyjXYNpEpMw4QO5KLH/a+udePCTbr9qi6BfyuGYwOGLE01del0p7gCHXHBR+ZQYm6wQMamaHyXhrRQdzZC2lAJSPYOjhUIfd1tigV+1RzZZ9a2ONmjc46Ldl1hopDTy1CqaPyFNS+e0FUWhKW+QuYEfUjKPioRXKPCB8TCen6KCv2+MQNi/PxyfPNcjpdIYz91XBWLPIXbGd+7eQKf0ez23r6Ame5Ky8=","eJzdkD9KBDEUxr9kgj5El0yQZdgqxgiWW1hMJVEDznZewc7SI2QEcQOCzpxg8QQeYUFrz7CFB/AIppAtJgrW+1Xvz+893veATRUB/CcM0HW1xCoVxSn7yFCuwdaJTJlxgNiSXPyy9929fhZYvXVHVQ34HbM9HjFiaWqoK649wRGangs+NrxE0+IBrcxQeS+N6CHu7EwaUMkItgkOVch9nc9Lxb7UmbJPHexxe4neOi1xm6HiwFOHUOqoPAW1714QlZaERf4CGNE8goKPWiT3iPAxkZBuiLJijx+63eJicvJ8vZhOlwgTfzOqi3n+gvXMn51c4f9odttA3/BKKhI="),
("eJzdkD9KBDEUxr9kgvsQXDJBlmELiTGC5RYWW0nUFGPnMSy1s8wI4gYEnTnB4gk8whYL23mGLTyARzCFbDFxwdqven9+7/G+B/xXEcB/wgA9rRZYp6I4Yx8ZyjXYJpEpMw4QO5KLX/Yu3ftngfWqPa7uAb9rBqMDRixN9XWttCc4Qt1xwUdmUKJu8IRGZqh8lEZ0EA/2ShpQyQi2Dg5VyH1dzErFvtS5si8t7EmzQmedluw2Q8Whpxah1FF5CmrfvSEqLQnz/AXMiPoZFHzUIrlHhI+JhHR9lBV7/MgNi8vx6evdfDJZIIz9zXBazPIXbGa2dnKFv6PZbT19AzK5Kw8=","eJzdkD9KBDEUxr9kgj5El0yQZdgqxgiWW1hMJVEDznZewc7SI2QEcQOCzpxg8QQeYUFrz7CFB/AIppAtJgrW+1Xvz+893veATRUB/CcM0HW1xCoVxSn7yFCuwdaJTJlxgNiSXPyy9929fhZYvXVHVQ34HbM9HjFiaWqoK649wRGangs+NrxE0+IBrcxQeS+N6CHu7EwaUMkItgkOVch9nc9Lxb7UmbJPHexxe4neOi1xm6HiwFOHUOqoPAW1714QlZaERf4CGNE8goKPWiT3iPAxkZBuiLJijx+63eJicvJ8vZhOlwgTfzOqi3n+gvXMn51c4f9odttA3/BKKhI="),
("eJzdkD9KBDEUxr9kwvoQlUyQZdhCYoxguYXFVhI1xdh5BTtLS8uMIG5A0JkTLJ7AI2whbOcZtvAAHsEUssXEha39qvfn9x7ve8B/FQH8NwzQk2qOZSqKM/aZoVyDrRKZMuMAMZBc/LH3w71/FVgu2uPqHvDbZmt4wIilqb6uufYER6g7LvjQDErUDZ7QyAyVj9KIDuLBXkkDKhnB1sGhCrmvi2mp2Lc6V/alhT1pFuis05LdZag49NQilDoqT0HtuzdEpSVhlr+AGVE/g4KPWiT3iPAxkZCuj7Jilx+5neJydPp6MxuP5wgjf7s3Kab5C1Yzazu5wuZodltPPw39Kuw=","eJzdkD9KBDEUxr9kgj5El0yQZdgqxgiWW1hMJVEDznZewc7SI2QEcQOCzpxg8QQeYUFrz7CFB/AIppAtJgrW+1Xvz+893veATRUB/CcM0HW1xCoVxSn7yFCuwdaJTJlxgNiSXPyy9929fhZYvXVHVQ24HbM9HjFiaWqoK649wRGangs+NrxE0+IBrcxQeS+N6CHu7EwaUMkItgkOVch9nc9Lxb7UmbJPHexxe4neOi1xm6HiwFOHUOqoPAW1714QlZaERf4CGNE8goKPWiT3iPAxkZBuiLJijx+63eJicvJ8vZhOlwgTfzOqi3n+gvXMn51c4f9odttA3+nSKg4="),
)


def rows():
    for lo,hi in PAIRS:
        row=np.zeros((17,345,3),np.uint8)
        for t,bits in ((235,lo),(245,hi)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),
                               count=17*345).reshape(17,345).astype(bool)
            row[mask]=(t,0,t)
        yield row


class Exact17XPTests(unittest.TestCase):
    def test_all_five_distinct_native_pairs(self):
        for row in rows():
            self.assertEqual(recognise(row),(360,15))
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.recognise_small_reward',return_value=None),patch('tracker.single_ocr',side_effect=AssertionError('OCR unnecessary')):
                out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(out,[('template_line','You have acquired 360 XP and 15 SP.')])

    def test_reject_missing_descender_and_extra_edge_ink(self):
        row=next(rows())
        self.assertTrue(colour_mask(row,'xp',235)[-1].any())
        damaged=row.copy();damaged[-1]=0
        self.assertIsNone(recognise(damaged))
        damaged=row.copy();damaged[-1,140]=(255,0,255)
        self.assertIsNone(recognise(damaged))
        damaged=row.copy();damaged[:,0]=(255,0,255)
        self.assertIsNone(recognise(damaged))
        self.assertIsNone(recognise(row[:16]))
        self.assertIsNone(recognise(row[:,30:]))
        self.assertIsNone(recognise(np.zeros_like(row)))

    def test_reusable_digits_and_ambiguity(self):
        for threshold in (235,245):
            table=digits(threshold)
            def glyph(label):
                shape,bits=next(iter(verified(threshold)['d:'+label]))
                h,w=map(int,shape.split('x'))
                raw=bits.to_bytes((h*w+7)//8,'big')
                return np.unpackbits(np.frombuffer(raw,np.uint8),count=h*w).reshape(h,w).astype(bool)
            body=np.concatenate((glyph('6'),np.zeros((9,2),bool),glyph('0'),np.zeros((9,2),bool),glyph('3')),axis=1)
            self.assertEqual(number(body,table),603)
            conflict={k:set(v) for k,v in table.items()}
            sig=next(iter(verified(threshold)['d:6']))
            conflict[sig].add('8')
            self.assertIsNone(number(body,conflict))
