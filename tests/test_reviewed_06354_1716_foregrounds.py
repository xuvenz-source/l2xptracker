"""Selected 17:16 evidence, exact 180/195 masks only; not raw RGB replay.

Both submitted archives contain identical chat rows. Reference labels are
visually transcribed separately; this data is not a training overlay.
"""
import base64,hashlib,json,unittest,zlib
from pathlib import Path
import numpy as np
from chat_native import colour_mask
from contextual_glyph_replay import reward_details
from reviewed_native_audit import item_comparison,status

ROWS=(1,2,3,4,5,6,7,12,13,15,16,25)
DATA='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'

def cases():
    data=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(data)!=19680 or hashlib.sha256(data).hexdigest()!='9a2d94de1ac5d504d75ed0f77b87af4c6f03a68c111c114423d00a55e21675be':
        raise ValueError('1716 foreground integrity')
    labels=json.loads((Path(__file__).parent/'fixtures'/'reviewed_chat_06354_1716_bundle.json').read_text(encoding='utf-8'))['labels']
    size=(19*345+7)//8
    for i,index in enumerate(ROWS):
        lo,hi=(np.unpackbits(np.frombuffer(data[(2*i+j)*size:(2*i+j+1)*size],np.uint8),count=19*345).reshape(19,345).astype(bool) for j in (0,1))
        if np.any(hi&~lo):raise ValueError('Threshold nesting')
        row=np.zeros((19,345,3),np.uint8)
        row[lo]=(194,194,0);row[hi]=(255,255,0)
        yield index,labels[f'row-{index:02}']['event'],row,lo,hi

class Reviewed1716ForegroundTests(unittest.TestCase):
    def test_exact_yellow_masks_and_native_numeric_research(self):
        seen=[]
        for index,event,row,lo,hi in cases():
            for t,mask in ((180,lo),(195,hi)):
                np.testing.assert_array_equal(colour_mask(row,'adena',t),mask)
            if event[0]!='adena':continue
            seen.append(index)
            strict,reason,tokens=reward_details(row,'adena')
            alternate,why,other=reward_details(row,'adena',alternate=True)
            self.assertEqual(tokens[3:4],other[3:4])
            expected=(event[3],)
            print('1716 paired Adena',index,status(strict,expected),reason,status(alternate,expected),why,
                  'numeric',status(tokens[3][0],str(event[3])) if tokens else 'unavailable')
        self.assertEqual(seen,[1,2,3,4,5,6,16,25])

    def test_yellow_badges_do_not_get_scored_as_green_items_only(self):
        seen=[]
        for index,event,row,lo,hi in cases():
            if event[0]!='item':continue
            seen.append(index)
            result=item_comparison(row,event)
            self.assertEqual(result['pooled'],'abstained')
            self.assertIsNone(result['word_failures'])
            for key in ('pooled','strict','context_alternate'):
                self.assertEqual(result['yellow_'+key],result['yellow_profile'][key])
            print('1716 yellow item',index,result['yellow_profile'])
        self.assertEqual(seen,[7,12,13,15])
