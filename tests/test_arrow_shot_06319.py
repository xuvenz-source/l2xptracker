"""0.63.19 live arrow stack and D-grade Soulshot foreground evidence."""
import base64
import unittest
import zlib
from collections import Counter
from unittest.mock import patch

import numpy as np
from chat_style import CUSTOM_COLOURS
from shared_item import item_candidate
from shared_consumable import recognise_d_grade
from review import ReviewQueue,candidates
from tracker import configured_ocr_rows,parse,xp_numeric_candidate

ARROW = (
'eJxjYBiugCOBgQlMK7AwMChUWChKMDA0MDBiU8qkABFnEQASAkwKnB0MDA4MjAewKGVc+MRh4xN1hs/3PtpYVDAqsDyp+Pi4n2HxzhcdGGoDZym4cKo5nDVhmWiUwizPFJR2crKKQ6DgLA8MpQatAko8kxScutg8JioxnDiorejUKaTg0tEagukvpw5BK88Piq6yKv4TGVQUjgosdPkpYOfitApDKYuiC8dEiQaBRR2TVDgahAQMOwIWOXQIKimWYwaB5DIWz54EnkkuJ4VZHCRnSBzLmWzgIhEouVEAIwjY+5nUj8kxn7d80vHxQUUFT+Lj4/1KHBrtHZhBMMAAALBxRR8=',
'eJxjYBiugCOBgQlMK7AwMChUWChKMDA0MDBiU8qkABFnEQASAkwKHB0MDA4MjAewKGVUPOKw4Yk6w+d7hTYWFYwKLE8qPj7uZli080UHhtrASQounGoOJ01YJhqlMMszBaWdnKziECg4yQNDqUCrgBLPJAWnLjaPiUoMHgc1FZ06hRRcOlpDMP3l1CFo5PlB0VVSxX8ig4qCq8BCl58Cdi5OqzCUsii6cEyUaBBY1DFJhaNBSMCwI2CRQ4egkmIpZhBIqrF49iTwTHLxFGZxkJwgccxnooGLQKCkoABGELD3Mikfk2Pul1zS8fFBRQFP4uH2fiUOjfYOzCAYYAAAJl4/1A=='
)
SHOTS = (
('eJxjYBiugEWBgfEBgwAHgwLzAeYGBgE8SpkEGBgZGDhYGAQYgQQDBx6ljBwPGxqSVIoOznNoYGGaY2OAR21Lg4IDp5CjgIqCIxMjoxILHqVOjgI8Tp0KnVwMCo0yDROV8ChVlPnBuNClz6WVQSCmycljPh6lAo0ODAGLHBY5NXAwOCqpeOBRysHQwMAwUSGQyYlFQWCikAKeMGBubmc82DbxRJsk8wH2jowLT/AYO8AAADy8I8I=',
'eJzd0C0OwkAUBODZ7QY2BLHgSCoepAfgCLubikrwKBSaE2z5aaghqScQepI2QSA5AtwCCSd4loQRo76MGOBfowh4wmhQ1EQBhqHSQABawYhvQTNU6FcIy2Tdnm1Q8hRPGbsLZMXQGUVOCiEVQ71D35dU9kB5HCpi6Dh+45oe0z3MYuOzC0NNbjGrbe2DhpskGUOBAAxoLr0iUw2J+UBsO6ItqnsxipruYfW4sbM/zQeq9SIb'),
('eJxjYBiugEWBgfEBgwAHgwLzAfYGBgE8SpkEGBgZGDhYGAQYgQQDBx6ljBwPGxqSVIoOznNoYGGaY2OAR21Lg4JDp5CjgIqCIxMjIxMLHqVOjgJ8Tp0KnVwMCo0yDROV8ChVlPnBuNClz6WVQSCmycljPh6lAo0ODAGLHBY5NXAwOCqpeOBRytGwgIFhokIgkxOLgsBEIQU8YcDc3s54sG3iiTZJYMB2ZFx4gsfYAQYAX3skzA==',
'eJzd0C0OwkAUBODZ7YoNQSx1JBUP0gNwhO2mohI8CoXmBK/8NDTB1BMIPQlNOABHgFsg6QmeJWHEqC8jBvjXGAJecBYU3SOGE6h2UIA1cKovWIEq+2ZepZvu4tnoczIT7J7JqzhzhjKtlDYCDRmGoaZ6ACoTbkigk+SDW37KD3DLbSiuAnWlx7z1bWCLbJoWArVgYEQLBEOuiUn4QO0q1VXNsRr3x9r18yHM/jhfh8Eh2w=='),
('eJxjYBiugEWBgeEBgwAHgwLzAeYGBgE8SpkEGBgZGDhYGAQYgQQDBx6ljBwPGxqSVIoOznNoYGGaY2OAR21Lg4IDp5CjgIqCIxMjoxILHqVOjgI8Tp0KnVwMCo0yDROV8ChVlPnBsNClz6WVQSCmycljPh6lAo0ODAGLHBY5NXAwOCqpeOBRysHQwMAwUSGQyYlFQWCikAKeMGBubmc82DbxRJsk8wH2jowLT/AYO8AAADmSI8A=',
'eJzd0D0KwkAUBODZzSKLWKzphBQvkgN4hN0lRUrtraysPcHGn5A0QnpRyEkMeACPoLewNCd4reAUU31MMcC/RhHwgtGg6B4FGIZKAwFoBSOGgmao0O8QNtmuv9qg5CVZMPYYyIrYGUVOCiEVQ73DxDfUjEFlElpiaJp8kObn/ASz3vvixlBTWiw72/mg4eZZwVCNAExpBa/ItDExH4jDSPRVW1ez4dh6+3wwsz/OF/B+IV0='),
('eJxjYBiugEWBgfEBgwAHgwLzAfYGBgE8SpkEGBgZGDhYGAQYgQQDBx6ljBwPGxqSVIoOznNoYGGaY2OAR21Lg4IDp5CjgIqCIxMjoxILHqVOjgI8Tp0KnVwMCo0yDROV8ChVlPnBsNClz6WVQSCmycljPh6lAo0ODAGLHBY5NXAwOCqpeOBRytHQwMAwUSGQyYlFQWCikAqeMGBubmc82DbxRJskMGA7Mi48wWPsAAMAsQ8kSQ==',
'eJzd0L0NwjAUBOCz48JCFCYdUooXlAEYwbZSpISeioqaCRx+QiLRpEcgZRIiMQAjwBaUZILXInHFVZ+uOOBfowh4wWhQdI8CDEOlgQC0ghFDQTNU6HcI62zbX21Q8pLMGXsIZEXsjCInhZCKod5h7BtqRqAyCS0xNE0+SPNzfoRZ7XxxY6gpLRad7XzQcLOsYKhGACa0hFdk2piYD8T+JPqqravpcGy9eT6Y2R/nC0NqIdw='),
('eJxjYBiugEWBgeEBgwAHgwLzAfYGBgE8SpkEGBgZGDhYGAQYgQQDBx6ljBwPGxqSVIoOznNoYGGaY2OAR21Lg4IDp5CjgIqCIxMjoxILHqVOjgI8Tp0KnVwMCo0yDROV8ChVlPnBsNClz6WVQSCmycljPh6lAo0ODAGLHBY5NXAwOCqpeOBRytHQwMAwUSGQyYlFQWCikAKeMGBubmc82DbxRJskMGA7Mi48wWPsAAMAq/IkRA==',
'eJzd0D0KwkAUBODZZJFFLJZUCileJAfwCLtLipTaW1lZe4KNPyFphO1FIScx4AE8gt7C0pzgtYJTTPUxxQD/GknAC1qB4nvsoRkaaQhASWgxFBRDhXp7v8l3/dV4GV3SBWOPnoxIrJZkIyEiyVBnMXEttWNQlfpADM2mH2TFuThBr/euvDFUVwbLznTOK9h5XjJUwQOBVnCSdEiI+UAcRqKvQ1PPhmOb7fPBzP44X1RhIdk=')
)

def row_from_masks(pair,blue):
    row=np.zeros((17,345,3),np.uint8)
    for data,t in zip(pair,(230,255) if blue else (180,255)):
        raw=zlib.decompress(base64.b64decode(data))
        m=np.unpackbits(np.frombuffer(raw,np.uint8),count=17*345).reshape(17,345).astype(bool)
        row[m]=(0,170,t) if blue else (t,t,0)
    return row

class ArrowShotEvidenceTests(unittest.TestCase):
    def test_native_arrow_and_review_choices(self):
        row=row_from_masks(ARROW,False)
        line='You have obtained 36 Wooden Arrow.'
        self.assertEqual(item_candidate(row,'adena'),(line,('explicit',('You','Wooden Arrow',36))))
        self.assertIsNone(item_candidate(row[:,30:],'adena'))
        reads=['You have obtained 26 Wiooden Arrow,','You have obtained 36 Wooden Arroy,','You haye obtained 36 Yrooden Arroy,']
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads) as read:
            out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(read.call_count,3)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0][0],'uncertain:item')
        self.assertIn('native pixel candidate: '+line,out[0][1])
        q=ReviewQueue();r=q.add('t',out[0][1],category='item')
        self.assertIn(line,candidates(r,parse,xp_numeric_candidate))
        events=[];totals=Counter()
        q.approve(r.id,line,parse,events,totals)
        self.assertEqual(totals['You','Wooden Arrow'],36)
        self.assertEqual(len(events),1)
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=line) as read:
            out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(out,[('line',line)])
        self.assertEqual(read.call_count,3)

    def test_five_real_d_grade_activations(self):
        for pair in SHOTS:
            row=row_from_masks(pair,True)
            self.assertEqual(recognise_d_grade(row),'Use Soulshot: D Grade.')
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('OCR unnecessary')):
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line','Use Soulshot: D Grade.')])
            self.assertIsNone(recognise_d_grade(row[:,30:]))
            altered=row.copy();altered[:,105:112]=0
            self.assertIsNone(recognise_d_grade(altered))
            altered=row.copy();altered[-1,150]=(0,170,255)
            self.assertIsNone(recognise_d_grade(altered))
            wrong=row.copy();wrong[:,:,0]=wrong[:,:,2]
            self.assertIsNone(recognise_d_grade(wrong))
