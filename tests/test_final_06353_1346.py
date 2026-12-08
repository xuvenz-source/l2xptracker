"""Final 0.63.53 evidence: reviewed votes and two exact green foregrounds.

No RGB background, window identity, or full OCR archive. Vote-only tests
do not claim exact prepared-input replay; the original ZIP is required.
"""
import base64,hashlib,json,zlib,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
from tracker import configured_xp_resolution,parse,parse_xp_resolution,xp_field_candidate
from replay_diagnostic_zip import validate_labels,compare_label
from shared_item import item_mask_reader,item_candidate,corroborated,strict_item_candidate
from glyph_gap_audit import audit_personal_item

VOTES=('YOu have acquired 615 XP and 41 SP.',
       'YOU have acquired #18 XP and 41 SP.',
       'YOu have acquired $16 XP and 41 SP.',
       'You have acquired 818 XP and 41 SP.',
       'You have acquired 818 XP and 41 SP.')
GREEN_VOTES=('You have obtained Necklace of Ceyotion Chain.',
             'You heave obtained Necklace of Devotion Chain,',
             'You have obtained Hecklace of Cesotion Chain,')
DIGEST='087d5353965a86af319ed881b0c6425732ad6ffdf715dd2ee0229f0b9bf1733d'
DATA='eNrt1bFu00AYB/DvLh/p2SrVxULIrTxcXQ8ZOpROHS/WITkTRTwAIlvHbgwMNqjBQRXEfgAUIR6gj2CpPABPgDr0AXgEztemtkUcQDCFePBJp79PvtP99AdY1YcBUDMKBBAjoHoCyJsCwAfY4CCrKBVAyhG5fvFHQLCMEv2BnkDWWFZ8kRfXezD6drrvvuTjzfzooNi+ig97H8f7eO+tU1TRY0coBtJCzCjaMh5Q4FQOEAKZUSqGvIryM+5jLsJ3NMp8DCKRiJTPxGxoB/2E8CCt7StMe87g++5jK3iS0WfXrpq+Ysf8uThzHsg4zVUVxV3FMoj5pzQPWGJRWy+MfcYgnNhCqolfOwLiY3QOMFVDjvIc9M8ABCi6VFmc+yoTd1HSuU/35BZ5v/05PZ2F3mH/62U86hRX3R033ejtRFNYP6tgJvxXZqA007kxc1SZOSALzFBjhtTNQGkGZW+hGSjNTLUZps3Ey8yQn83A35mBGzO8bga1GVBkoZlNY+bFLHRLM6DNFGszq2XGK4mQlmjTDDfXI27JNnvmofd07MmWaNkz1m3PKMYSAYloiTZ7BmWGou3mNXuG+tFrJ2qJGjN8boY4wcAO2o7gtmdyY0ZOHGE5LfsyZtQW+WB6xlMnXfdErO/b2kyrmWbPLDdT7xljhiw3M++ZX5shv28G/sgMn5uB5WbueuY/NPMDVxC40A=='

def green_cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=3280 or hashlib.sha256(raw).hexdigest()!='a8f0da34a7ca62b67d1775f8b360db4ec1848c5eb8f7e31fc3cee1f5666fb67b':
        raise ValueError('Final green mask integrity')
    size=(19*345+7)//8
    for i,name in enumerate(('Necklace of Devotion Chain','Charcoal')):
        lo,hi=(np.unpackbits(np.frombuffer(raw[(2*i+j)*size:(2*i+j+1)*size],np.uint8),count=19*345).reshape(19,345).astype(bool) for j in (0,1))
        if np.any(hi&~lo):raise ValueError('Threshold nesting')
        row=np.zeros((19,345,3),np.uint8)
        row[lo]=(0,249,0);row[hi]=(0,255,0)
        yield name,row,lo,hi

class Final06353EvidenceTests(unittest.TestCase):
    def test_reviewed_label_file_binds_all_eighteen_rows(self):
        doc=json.loads((Path(__file__).parent/'fixtures'/'reviewed_chat_06353_1346.json').read_text(encoding='utf-8'))
        labels=validate_labels(doc,DIGEST,[f'row-{i:02}' for i in range(1,19)])
        self.assertEqual(len(labels),18)
        self.assertEqual(labels['row-01']['event'],['xp','You','XP / SP',818,41])
        self.assertEqual(labels['row-03']['event'],['item','You','Necklace of Devotion Chain',1,0])

    def test_recorded_xp_disagreement_preserves_only_correct_sp(self):
        reads=list(VOTES[:3])
        retry=Mock(side_effect=VOTES[3:])
        # Exercise resolution on recorded votes; no prepared-pixel equivalence claim.
        row=np.zeros((19,345,3),np.uint8)
        with patch('tracker.colour_category',return_value='xp'),patch(
                'tracker.colour_mask_for',return_value=np.ones((19,345),bool)):
            result=configured_xp_resolution(row,reads,read=retry)
        self.assertEqual(tuple(reads),VOTES)
        self.assertEqual(retry.call_count,2)
        self.assertEqual([v for t in reads if (v:=xp_field_candidate(t)) is not None],[615,818,818])
        self.assertEqual(result[0],'sp_partial')
        self.assertEqual(parse_xp_resolution(*result),('xp','You','XP / SP',None,41))
        label=dict(state='reward',event=['xp','You','XP / SP',818,41])
        self.assertEqual(compare_label(label,[result],parse,parse_xp_resolution),'correct_partial')

    def test_new_green_foregrounds_preserve_native_candidate_and_strict_audit(self):
        for name,row,lo,hi in green_cases():
            with self.subTest(name=name):
                a,b=item_mask_reader(row,'item')()
                np.testing.assert_array_equal(a,lo)
                np.testing.assert_array_equal(b,hi)
                expected=f'You have obtained {name}.'
                candidate=item_candidate(row,'item')
                if name=='Necklace of Devotion Chain':
                    self.assertEqual(candidate,(expected,('implicit',('You',name,1))))
                    self.assertIsNone(corroborated(candidate,GREEN_VOTES))
                if candidate is not None:self.assertEqual(candidate[1][1],('You',name,1))
                audit=audit_personal_item(row,'item',expected)
                self.assertEqual(audit['status']=='verified',strict_item_candidate(row,'item',(expected,('implicit',('You',name,1))))==expected)
                print('06353 final strict item audit',name,audit)
