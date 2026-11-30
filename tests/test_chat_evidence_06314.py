"""Five visually labelled v0.63.14 review rows; threshold masks only."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import recognise_small_shot,colour_mask
from small_reward import recognise,recognise_small_adena_mask,small_adena_library
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS

DATA='eNrt10tu2zAQBuC7eK3FvEQOz2J4IdMyumoX7f3Rf0jJj7Z2k9QNgsAB4ogiORx+0sjKdsvD5vuXbz82w3Y7DmJDGVjHYeNG+NGKDyHGJ9pJ8JfjFDnOeT9ofdIPq62nMEWYq8ZBNfN5dNXqmJUioM08s5sY+jHXvAi5s6BVcCICxqe7uWC4+8hijH4sgFkYPFvMYgScM1IaaRLLgi4sX8yN0W2FdY6YkdLESCN+x8iukAthOmbE1tpuIyDG9jQ0UkC3GHJUyjSTutJBtDBVRXbCDiBTS55lsxv+4MdXfvZIP7r0o+5H3Y+u/eiOH61+/Ag/6n7U/ejar65+fOHH3S+9qx891q+e/NLb/OgFfumGn5/8dhCUe8XMz2J+FvNDijk9i/kdillfWcz6LOYPUcz8OYrZn8X8wGK2YTMd5q/TUs0amglf123TbaPLOrIsKQiag6wnwEwn1N69HjoXFGKmPoBwy2OsVC1UIrFjLtX2MJ2RFyrItGZOuFaTxgaipqxGjOSEQCkatDcaufQBcBwRUKjGOogxUYr6bo1MwYAWGLDtGF+K2NFD3WNGrmA7TkLHILcWvgc0i8dWBMRx+LbL7S0gt/BIoFI8SrwSMjT3yDBuB3QzUlTqi2c/YDq8sUutRy4Txh6jAUNjbBlBJqPlXj7ry7/rR6a66tsv+vsX6Hu7gk3fokF7PDTb/Xepbyd9udCnRV/+j751fT/r26IfKcqqTxf6ftKfVn27pU839flN+uS66scds+qn3/XlpN9i0LW+RZS36PtZ31b9+axvr9CXS32+o6+LvuF7kFf9HPrU9XXV3zX/50vFX18q8mf+D6G+80tF+RgvFdOne6nY/QQzqStv'
READS={
1:['Use Soulshot: Hi Grade,','Use Soulshot: No Grade,','Lise Soulshot: Ao Grade,'],
2:['Use Soulshot: Nios Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Ao Grade,'],
3:['Use Soulshot: No Grade,','Use Seulshot: Wo Grade,','Lise Soulshot: Heo Grade,'],
5:['Use Soulshot: Nie Grade,','Use Soulshot: No Grade,','Lise Soulshot: Heo Grade,'],
}
def rows():
    for i,kind,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((19,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(180,195,215) if kind=='adena' else (230,250,255)):
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][m]=(level,level,0) if kind=='adena' else (0,170,level)
        yield i,kind,row

class ChatEvidence06314Tests(unittest.TestCase):
    def test_verified_adena(self):
        row=next(row for i,kind,row in rows() if kind=='adena')
        for t in (180,195):
            mask=colour_mask(row,'adena',t)
            self.assertEqual(recognise_small_adena_mask(mask,t),(98,))
            lib={k:set(v) for k,v in small_adena_library(t).items()}
            lib.setdefault('d:8',set()).update(lib['d:9'])
            with patch('small_reward.small_adena_library',return_value=lib):
                self.assertIsNone(recognise_small_adena_mask(mask,t))
        self.assertEqual(recognise(row,'adena'),(98,))
        self.assertIsNone(recognise(row[:,26:],'adena'))
        with patch('tracker.single_ocr',side_effect=AssertionError('verified Adena bypasses OCR')):
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0][0],'template_line')
        self.assertEqual(parse(result[0][1]),('adena','You','Adena',98,0))

    def test_soulshot_masks_and_pipeline(self):
        for i,kind,row in rows():
            if kind!='shot':continue
            with self.subTest(i=i):
                self.assertTrue(recognise_small_shot(row))
                self.assertFalse(recognise_small_shot(row[:,26:]))
                with patch('tracker.single_ocr',side_effect=READS[i]):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertIn(result[0][0],('line','template_line'))
                self.assertEqual(result[0][1],'Use Soulshot: No Grade.')

    def test_explicit_other_grade_blocks_recovery(self):
        i,_,row=next(rows())
        reads=['Use Soulshot: D Grade.',READS[i][1],READS[i][2]]
        with patch('tracker.single_ocr',side_effect=reads):
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))
        self.assertEqual(result[0][0],'uncertain:consumable')
