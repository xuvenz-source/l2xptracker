"""Visually inspected 0.63.50 11:31 UTC review, exact green foreground only."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from verified_rewards_06330 import recognise
from tracker import configured_ocr_rows,parse

DATA='eNrt079KAzEcB/Bf0mDTch65UEoFqWma0aGDg2NaT7hOurqpk47t1PGuf/SuaOkVH0CKD+AjOPgc4uADFDc37670j1IcxKn4G/LjF76EJPABWNeiADjpggCIlgvpbjIWXGhHvbgUxQJQ3AmLFiY1YJaMhoZqvLN8rHjWj29lOH9p7BZaljpAaPukky+SUkcNjApL5U/n0WMubAo6Q0iICeVCtz0pHA8PRU67hILjz6OsxyQZiVofO6FMB1xUdchzjpfhVDiSNJW9eFfNt3h1UjrMqKPo3GAixk6QVfruY8NSOzjzLudRUrJpCC4b+yNFvaztMq7sHhc13Q44RcSzFl+AJHFuAIZ2nRHtSaB1LknAyoBUdM0a+MNZFKU2cVmbaLD14DfuW7dmuntpGfYFuzb6e5XXomk78F9rZYZNzZi/NAOxmdTUzP7cjLnSDE7MoC9maGyGrTYDsZlhbAZmZnBkRpAm+WYG/bkZmJphy2bgBzNGYuYsMmPMzFzFZp5MY93NfAJ0Hnk2'
LINE='You have obtained Blue Diamond Necklace Gem.'

def sample():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    size=(19*345+7)//8
    if len(raw)!=2*size:raise ValueError('Mask length')
    lo,hi=(np.unpackbits(np.frombuffer(raw[i:i+size],np.uint8),count=19*345).reshape(19,345).astype(bool) for i in (0,size))
    if np.any(hi&~lo):raise ValueError('Threshold nesting')
    row=np.zeros((19,345,3),np.uint8)
    row[lo]=(0,249,0)
    row[hi]=(0,255,0)
    return row,lo,hi

class Bundle1131ChatTests(unittest.TestCase):
    def test_review_recovers_exact_verified_item_without_ocr(self):
        row,lo,hi=sample()
        self.assertEqual(recognise(row,'item'),LINE)
        with patch('tracker.tahoma_active',return_value=True),patch(
                'tracker.single_ocr',side_effect=AssertionError('Unexpected OCR')) as ocr:
            out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(len(out),1)
        self.assertEqual(out[0][0],'template_line')
        self.assertEqual(parse(out[0][1]),parse(LINE))
        ocr.assert_not_called()

    def test_exact_pair_rejects_single_threshold_change_extra_ink_and_wrong_colour(self):
        row,lo,hi=sample()
        y,x=np.argwhere(hi)[0]
        changed=row.copy();changed[y,x]=(0,249,0)
        self.assertIsNone(recognise(changed,'item'))
        extra=row.copy();extra[0,20]=(0,255,0)
        self.assertIsNone(recognise(extra,'item'))
        blue=row[:,:,[0,2,1]].copy()
        self.assertIsNone(recognise(blue,'item'))
        self.assertIsNone(recognise(row[:,:250],'item'))
