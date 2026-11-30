"""The disputed v0.63.13 Adena rows use a four-pixel word gap."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import colour_mask,parts,signature
from small_reward import recognise,recognise_small_adena_mask,adena_word_layouts,small_adena_library
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS,row_group

DATA='eJzV1ktu4zAMBuC7dO3Fz0dk6ixBFq5q3/8IQ0qxozRu6inSASaLxLIlitYHEjmfaSAbzmcdWIY8UMrDmyX4h7F+zC+13SIsmP0bVp9wnUTbTF0vCWJQMyptJWiiWRXvmJVHYJGPeSQuYqPPA/sjnyAW0U+UPa7fyZwUJYtCM0kMGMlHPkFihQnsRJFEqSvYJiS1TByJks0epI0KzJ8akUyaFzBpbKK65PoqnqjMdSQRhiJ2JjLzMJOv8+h+55ooUR35SvYYyffIVvzEIlGNRCN1hudLnqm0HDD6qzFLSTRDyiJ58k0XH4z1nY39N54b3i7DcY3xxxql05h5X+P9iYY2DfiENjJ61OBNA66BBw1+sUYkalY0NLjXYObQ4FUDH6GhVcMZvtDQHQ28TAObhh9Jp5GeatCq0Y6lavBNox1Ir6F7Grhp6C9pUKdhVw3eNLCjoeg0Rpo2jWTjqnFxj3Gg7C3r9J8UCX1TJF3Lwl7L2mPxMAdZyL4okvS5SMgaixwoEnsoktOvF8lfaDwpEjpcJHS4SF6g0bWsViQ1re9b1rRppH+pga5lya1l0Z0GNQ1sGrE4o2rgTgM/1KBNA7sa1GvgsWV5WrHhVQN9y8J9y/qkIVeNaKT+R+PWsmTT6FrW5Q+ejAUe'

def rows():
    for i,height,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((height,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(180,195,215)):
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][m]=(level,level,0)
        yield 138 if i==1 else 128,row

def describe(mask,threshold):
    lib=small_adena_library(threshold)
    layouts=adena_word_layouts(mask)
    out=[]
    for words in layouts:
        for i,(a,b) in enumerate(words):
            segments=[(a+l,a+r) for l,r in parts(mask[:,a:b],1)] if i==3 else [(a,b)]
            for l,r in segments:
                sig=signature(mask[:,l:r]);out.append((i,sig,[k for k,v in lib.items() if sig in v]))
    return (threshold,out)

class AdenaSegmentationTests(unittest.TestCase):
    def test_real_disputed_amounts_at_original_heights(self):
        for value,row in rows():
            with self.subTest(value=value):
                for threshold in (180,195):
                    mask=colour_mask(row,'adena',threshold)
                    self.assertEqual(len(parts(mask,5)),4)
                    self.assertEqual(len(adena_word_layouts(mask)),1)
                    self.assertEqual(recognise_small_adena_mask(mask,threshold),(value,),describe(mask,threshold))
                self.assertEqual(row_group(row,CUSTOM_COLOURS),('adena',))
                self.assertEqual(recognise(row,'adena'),(value,))
                with patch('tracker.single_ocr',side_effect=AssertionError('verified Adena must bypass OCR')):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                self.assertEqual(parse(result[0][1]),('adena','You','Adena',value,0))
    def test_exact_digits_and_required_words(self):
        _,row=next(rows())
        for threshold in (180,195):
            mask=colour_mask(row,'adena',threshold)
            words=adena_word_layouts(mask)[0]
            a,b=words[3];digits=parts(mask[:,a:b],1)
            chunks=[mask[:,a+l:a+r].copy() for l,r in digits]
            gaps=[digits[j+1][0]-digits[j][1] for j in range(2)]
            changed=mask.copy();changed[:,a:b]=False;x=a
            for j,k in enumerate((0,2,1)):
                chunk=chunks[k];changed[:,x:x+chunk.shape[1]]=chunk
                x+=chunk.shape[1]+(gaps[j] if j<2 else 0)
            self.assertEqual(recognise_small_adena_mask(changed,threshold),(183,),describe(changed,threshold))
            lib={k:set(v) for k,v in small_adena_library(threshold).items()}
            lib.setdefault('d:6',set()).update(lib['d:8'])
            with patch('small_reward.small_adena_library',return_value=lib):
                self.assertIsNone(recognise_small_adena_mask(mask,threshold))
            a,b=words[-1];changed=mask.copy();changed[:,a:b]=False
            self.assertIsNone(recognise_small_adena_mask(changed,threshold))
