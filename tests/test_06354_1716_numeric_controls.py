"""Exact 180/195 foregrounds for all remaining accepted 17:16 cash rows."""
import base64,hashlib,json,zlib,unittest
from pathlib import Path
import numpy as np
from numeric_glyph_overlay import collect_overlay,compare_reward
from paired_reward_glyphs import candidate_details
from test_reviewed_06354_1716_foregrounds import cases

ROWS=(17,18,19,20,21,22,23,24,26,27)
DATA='eNrt28Fr21YcB/AnWW7V4K3Pzthi8MyTItIdejBmB6+E8exoRYZC2G23edBDd3PpxYVSpDTt5NGtsXfqZTC37Jw/wR6jTWEQ2O7FbP4DvOyywQ6TZDeRyyR/PZwWtJdDfIgOwejDV+/7+4mQpP6oDSIHn0whhN2mshR5qcxI8EeFer+oVEnZdtSl0ncjvj+6QP54fn2z0pIUaevp24WIaz/uMvPcBn/2vtIpXyU75NGG5URcWrpL9UyX1b48Y3V04pB2zqhG/A9qzc2W62Pto7yx3SF9+1b7aIP/+6WKZqqdNZv23K6h2pzrppNjEV9B/nulfr+R+cZ8tqrwBmO9Rrsc8RWcfSCvPymmDj8Yub8PWYtuF82bRPwIM5FmfgzM/Pb8+sVFzJiemV60GfpfzfClmdEVyzPTNeuBGeKZyUWZ+Upev1xMPcg/PjbzubjfkmeGNhlVMTMVq1RQgJzxzCj6eyvFyv4QyBk5a6TzZVMFzEhqT/E+MoiZ3U/vjLY7ZcRMjTk5Q+1EmdkI5Yy2X02vKtYekDOtJttpHa0fiBsuCWbYqZjRJjnz62JmdBM0I782M8c5k/PMMB5n5o1QzkzNWOKGS17O3OjDZq5RPGdUPGfWYsyUZnPm3hwzl07MVFNLzhn/2UwrDZCcCczc6IucEWYsmoFzBjVj+mayOpgz9/CcWaKZk/OMxvrpXGzOPDnOmYkZkTPJM3Prb7gDYDLWm3lmqCxtPS1Cvdl5Ce/NBngHoOEdALVjO4BJznSD8wztI71ZPjjPcNGbCTNzzIRzJjCD9WaeGbg3W8AMW5qZcG9G+7G9Wfg80+SiN0uqmT8VGTXDz0bzeilnmPzF1xcrUM4UpctXOjJmxnuIsu4QyAz/a3V0xYbMMLMtGxx5NqOsag5yRpSZSdd8ODEzZN9uuj+L+y15vdlCZlIxZmbOM5iZt/zezDNjWrFmlBfnGTKwPTPOKzbj5wyf9maUSV4kGVDOCDOJ7QBYU1XADqDJ35TnPZtNezOVp88XPmkivZnyoXz/oa4AOSPJ2R3D6pxBzDhq9ejCwUPEDN9lbe9gbwM5w7ZKO23vf0DOM+NxdfNm9rG44RKXM0szM9ubzTdjTHPGN+PGmlFCZmwjMpNOy8xxzgRmmOxlkgXkTGs8FGYSmjNNG+6a6318PsNWipXxEMmZLMXnMy7SNb8bdM2m3zVfQszUdAneA9Cku6tKHdoDEPMZYWaemdn5DMPnMzSdRXdnXHw+Y+LzmXgz4d5M0wi8ByDmM0k1c7sCdwCSAfdmUhbuzYjrwL3ZbhXuzX5gcAdQpXN6Mz9nfpnsNe99Zg5yVwmQM6zidwBH4n4TZrCcAcwYL/aaXcc8BTO1JZoJ7TXvxXbN4ZyZmBG9WSLN4O8ClPF3AagDvz/j8kfoTNM/rIMzzeoYfxeAzNkDCJlR2fx3AQ6nZsRMM6G92SJmdCnGzExvBpiZ9GZ+zvCeEWvmZD6zy87lDP6KzYTnMw2V9Di2ByDMJDZnCmvwsxnN4HsAK/geQBveA1CuwXsA8jtD9NnMUbE9AP888xONfTYLz2c2VXGeSWjOFNRlmZnZA4DNmJ4Z5DwjB2bs12Am/P7MAYX3ACrq/+488w8Q6q7G'

def controls():
    data=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(data)!=16400 or hashlib.sha256(data).hexdigest()!='f40e1b3cb7a458eaa8856c7233f27818da1d42e4a93b8b26e45785e294c2c176':
        raise ValueError('Cash control integrity')
    labels=json.loads((Path(__file__).parent/'fixtures'/'reviewed_chat_06354_1716_ocr.json').read_text(encoding='utf-8'))['labels']
    size=(19*345+7)//8
    for i,n in enumerate(ROWS):
        lo,hi=(np.unpackbits(np.frombuffer(data[(2*i+j)*size:(2*i+j+1)*size],np.uint8),count=19*345).reshape(19,345).astype(bool) for j in (0,1))
        if np.any(hi&~lo):raise ValueError('Threshold nesting')
        row=np.zeros((19,345,3),np.uint8);row[lo]=(194,194,0);row[hi]=(255,255,0)
        event=labels[f'row-{n:02}']['event']
        if event[0]!='adena':raise ValueError('Wrong control label')
        yield n,row,event[3]

class NumericControlTests(unittest.TestCase):
    def test_held_rows_do_not_supply_training_shapes(self):
        training=[(i,row,event[3]) for i,event,row,_,_ in cases() if i in (1,3,4,6)]
        overlay,report=collect_overlay(training)
        self.assertTrue(all(set(a['sources'])<=set((1,3,4,6)) for a in report['added']))
        results=[]
        for n,row,amount in controls():
            before=candidate_details(row,'adena')[0]
            after=compare_reward(row,overlay)[0]
            self.assertIn(after,(None,(amount,)))
            if before==(amount,):self.assertEqual(after,before)
            results.append((n,before,after))
        self.assertEqual([r[0] for r in results],list(ROWS))
        print('1716 extra held numeric controls',results)
