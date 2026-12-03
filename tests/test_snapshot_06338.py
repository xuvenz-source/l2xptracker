"""Foreground-only replays of 0.63.38 recent snapshot review/partial rows."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows,parse
from verified_rewards_06330 import recognise

SAMPLES=(
('adena',9,154,'You have earned 94 Adena.',(
'eJxrY2BQYIAAFnZGhgYHBgZBBgYOqBAjs8KBAgEGBrb2iUzHJ8xhbhdNPHygJUDEpjD5wGIVhw4hn8YJKi4nJyiqsEoauXAItAoo8UxScJEUVHLhCGRS8ZjIxqLowjFT5Ye8kYv/RMbvD34KP/FpBEm5KbBwTBRicWAQUHJpFFJwVjnQadjD2JTiclCAiUUg0MBlpkDFBSWbxAc2lYJyNuyMLMLHJ8o5AAAtJiuP',
'eJxrYmBQYIAAFnZGhgYHBgZBBgYOqBAjk8IBAwGgVLsg0+EJc5jbRRMPH2gJELEpTDywWMWhQ8ijcYKKS6eAogqroJILh0CrgBLPJAUXSRAnkEHFYyIbi6ILx0yVH/JGLv4TGb8/+Cn8xKeRI5BJxU2BhWOiEIsDg4CSS6OQgrOKQ6dgByOTistBASYWhkAFoKEFF5RsEh/YZArK2bAzsggfnyjlAAAwIig0')),
('xp',12,200,'You have acquired 239 XP and 8 SP.',(
'eJyNzzFqAkEUBuB/xsVVsHhsKaLDOEWKFC5YmO5pHsLewiPMEXbVkK0C8QpeRFCSVnICEQ/irEEFK//qwcfj588Bg0sa0LXPuo7Dyb7r5QaABn9rV0FpGCm9vjU2o/SUTbtgKoSP201p5KVJNoKJtMuUxjsVO04MsxH6CLAy0dxlZJFTvkTi2Le4Arc4uAA9q/BV/GLluFS+AplA/j+QK1FJBUyhQ2aQ0AELpbS7AMY02NshDsN0ncXt+KeFCH999p3xdcN9zWOehjPq/iyq',
'eJyNzzFqAkEYBeA346IbkOXHMggZNn9hYeHCFtr9hkGYW+QIc4TZxMStvYIXWSHEVjyBiAfJbIIGrHzVg49XvAAY/CaF7qy66MUqPvP2CoCGVJpbqI2goPEsbabF2S0yCFVWTtumNnakKE9gErBTGi9UfcnAiBhLHxHWSN7YUY5AYYkBi+9LC/x+5AhPOfBZ7bBmqeFbsBr2b4GgrIqLWgk9RHiF1ewQQWluIWBOk31eoimLjes+9r77SHB4Fj+cXz78v7nN3fADWosr1w==')),
('shot',12,139,'Use Spiritshot: No Grade.',(
'eJxrYWCQYWJpUGBo4HFgkGFgaBBoYOBgYBBgYRBg7ACzmAQPMzKdDJ+zIX2CIg8To5+chJODgIKjkosgkxOrgoODgoJDh4cSY8cSjyYVDYaWFo4nLJ2CHM8PsIp08rm0MghN2MnSMtFOkamBYdFEBY0JC5iEBBQmCqmwMDgwsAipsAqoKLixMAkpuTAaFDyweOSSriSRwuHMYOPs1q7AALSeAQ0woQsAzUEGABm4I1E=',
'eJxrYWCQYWJpUGBo4HBgkGFgaBBoYOBgYBBgYRBg7ACzmAQPMzKdDJ+zIX2CIg8Do5+chJODgIKjkosggxOrAoODgoJDh4cCY8cSjyYVDYaWFo4nLJ2MHMcPMIp08ri0MghN2MnSMtFOkamBYdFEBY0JC5iEBBQmCqmwMDgwsAipsAqwKLgxMAkpuTAaJByweOSSpiSRwuHMIOHs1q7AALSeAQ0woQsAzUEGALUTIlg=')),
('shot',12,139,'Use Spiritshot: No Grade.',(
'eJxrYWCQYWJpUGBo4HFgkGFgaBBoYOBgYBBgYRBg7ACzmAQPMzKdDJ+zIX2CIg8To5+chJODgIKjkosgkxOrgoODgoJDh4cCY8cSjyYVDYaWFo4nLJ2MHM8PsIp08rm0MghN2MnSMtFOkamBYdFEBY0JC5iEBBQmCqmwMDgwsAipsAqoKLixMAkpuTAaFDyweOSSriSRwuHMYOPs1q7AALSeAQ0woQsAzUEGABD0Iz8=',
'eJxrYWCQYWJpUGBo4HBgkGFgaBBoYOBgYBBgYRBg7ACzmAQPMzKdDJ+zIX2CIg8Dox+fhJODgIKjkosggxOrAoODgoJDh4cCY8cSjyYVDYaWFo4nLJ2MHMcPMIp08ri0MghN2MnSMtFOkamBYdFEBY0JC5iEBBQmCqkwMDgwsAipsAqwKLgxMAkpuTAaJBywWOSSpiSRwuHMIOHs1qbAALSeAQ0woQsAzUEGAJkNIgM=')),
('shot',12,190,'Use Blessed Spiritshot: No Grade.',(
'eJx1jLFKA0EURe+8PMgEFpxdFqsUL2uadGunkGIWBxzSaPIH6VIm3RYWcR1x7dw/SOdPWFgEtDJ+gqD+h2thIegpLtzD5QagXAOwR9yDVcAWnTUMGaik1YoAVmB0DKRd6dOI/fwpGuv9ycPn1Rj6ROF+LxqINuK/o8hcTBYjYiLWoZKykYrtYXpr3DUQQvzcSyjeXdLFatcgnQ2Pk7RLM1MMhme13fAIsnGY+rvUn0P7gutGhGAElTIoMjtt7w+IksypfPlW3vSX73a1rV9c/oiQd+vF6wd+YPyN+cfbX+0L+4ktpw==',
'eJx1jLFKA0EURe+8feIEtni7LJIixWRNk27TWVjM4oBDGk2+IOls021hEddR1srkD9L5ExYBBS0E/Qn/w7WwCJhbXLiHywlAtQRgT7gDq4CAaAkhgUpbrAhgBUYkMO1Ln8fs529xTx+Nn79vT6HPgKeDuG+0GP9bZe4SWAzBRKxDjWplaraj7EHcXasPyXsnpeTzhq4Xj2vwdDBKs0OaStkfXDR2w0OYjcPErzJ/Ce1LbtYGBDGolaDM7aTVH4PS3Klitq3uu7MXu3DNhyu2CEWkr75e8RfG/5E93O6sH7FYKxA=')),
)

def rows():
    for kind,h,w,line,pair in SAMPLES:
        row=np.zeros((19,345,3),np.uint8)
        left=24 if kind=='shot' else 23
        low={'xp':235,'adena':180,'shot':230}[kind]
        for packed,t in zip(pair,(low,255)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[5:5+h,left:left+w][mask]=(t,0,t) if kind=='xp' else (t,t,0) if kind=='adena' else (0,170,t)
        yield kind,line,row,low

class Snapshot06338Tests(unittest.TestCase):
    def test_exact_rows_and_pipeline(self):
        for kind,line,row,low in rows():
            with self.subTest(line=line):
                self.assertEqual(recognise(row,kind),line)
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified row')):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                self.assertEqual(parse(result[0][1]),parse(line))
                self.assertIsNotNone(parse(line))

    def test_changed_mask_clipped_and_wrong_colour_abstain(self):
        for kind,line,row,low in rows():
            with self.subTest(line=line):
                self.assertIsNone(recognise(row[:,25:],kind))
                self.assertIsNone(recognise(row,'xp' if kind!='xp' else 'adena'))
                changed=row.copy()
                channel=2 if kind=='shot' else 0
                y,x=np.argwhere(changed[:,:,channel]==255)[0]
                changed[y,x]=(low,0,low) if kind=='xp' else (low,low,0) if kind=='adena' else (0,170,low)
                self.assertIsNone(recognise(changed,kind))
                changed=row.copy();changed[0,100]=(255,0,255) if kind=='xp' else (255,255,0) if kind=='adena' else (0,170,255)
                self.assertIsNone(recognise(changed,kind))

    def test_spiritshot_experimental_gate(self):
        for kind,line,row,low in rows():
            if kind=='shot':
                with patch('tracker.tahoma_active',return_value=False),patch('tracker.single_ocr',return_value='') as ocr:
                    list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertGreater(ocr.call_count,0)
