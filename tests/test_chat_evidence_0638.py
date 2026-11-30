"""New v0.63.8 evidence replay; only thresholded chat glyphs retained."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import recognise_small_shot,recognise_wisdom_chain
from tracker import configured_ocr_rows,recover_wisdom_chain
from chat_style import CUSTOM_COLOURS

DATA='eNrtmN1u2zAMhd8l174gKVqiniXohaO62C6GXazvjx1KceO2adIV3ep2ChDD+jumDj/RQfZ7Hna/vv283w37vQ6iQx44jMPOlPDhgosQ44p2lKWLDH3WbuqYtNuiSxeWCHMJflNUbR4thGJYFV1QZ57ZVBTjWKuWhcxY0MrocEG/mqkJppuNLMoYxwOwCpNn9VUMwTkhpJEm0SQYwuOzmjKGNXOYXdNDmhhh+Hf06DKZEJZjhW+t7tYFMbeFETwEDIsixkCJZgoW6FZCZioB0QkbhaJBoyXZ3QxX/dN38o/cP+zn5B81/6j5R4/9owv+eRjF/WP3L77NP1r8o+YfNf9o7V+ksvjHK/+wB/cvwr8bOCgdxg7jVmAMHcZ/C6NtF8b00TBqh7HDuJXKOHYYPyeM8xeEMXYY+2/GrcCYOoz9Nb0VGPPmYbxmZofxy8DI/Y/GTuN2aPzc/zRS/9X4lWi0Yff9fv5xhDHATIkEM6u40PLxPWnrqkxK86yedfV9L3PT4rw+F6CzAmiJnOYaLys8bCkB+y54yiHlogeKPNd9BEGGsCuckWTwUJPjffDscWSfCQvBDaTVGvBIkAI1NMbKu9VHwREMjFKxxzg6/bl1JnJYBbJfxCbvzlwb6nrg1s8QTe6/C2DSGQHch7kKsAvcucCUCnLjEN1VAXcsrQR4LaDqILuAa2VqEcBTj6aSPeELy6eTgDSB5oFqbKetBmNVIHpS1AU8i37kiwtUD7CzKoDFAAjTA9I5Y8rMecKExJNnAVCJ3SIL5kkF88gCDokLJGxh8liPx/Q1ZOlTsujvkEUPZNGaLDpHFhKZ6DlZ3MBo2s/IoiNZdCTLZ71EFp3IOuW1kVXzSpfJoleQRZfIojeTxSuy6AlZ5GQtWVjIopfIKieyYiPLFrKO70DTeIas+jql/6SC6UMFkw+oYPn9K1j88wqmxwq2EugV7ApZdJ6sXsEeVzB9sYLxO1WwdLaC3fwGTUdekA=='
ITEM_READS={
    8:['You haye obtained Necklace of Yisdom Chain.','You heave obtained Necklace of Wisdom Chain.','You haye obtained Hercklace of Yisdom Chain.'],
    10:['You have obtained Necklace of Wisdom Chain.','You heave obtained Necklace of Wisdom Chain,','You haye obtained Necklace of Yisdom Chain.'],
}
SHOT_READS={
    2:['Use Soulshot: Ho Grade,','Use Soulshot: Noe Grade,','Lise Soulshot: Heo Grade,'],
    3:['Use Soulshot: Ni Grade,','Use Soulshot: Noe Grade,','Lise Soulshot: Heo Grade,'],
    4:['Use Soulshot: Hi Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Ao Grade,'],
    7:['Use Soulshot: Wis Grade,','Use Seulshot: Wo Grade,','Lise Soulshot: Heo Grade,'],
    9:['Use Soulshot: Ai Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Heo Grade,'],
    12:['Use Soulshot: Ho Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Heo Grade,'],
}
DEFAULT_READS=['Use Soulshot: Hi Grade,','Use Soulshot: Wo Grade,','Lise Soulshot: Heo Grade,']

def rows():
    for i,kind,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((16,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(230,255) if kind=='shot' else (230,250)):
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][m]=(0,170,level) if kind=='shot' else (0,level,0)
        yield i,kind,row

class ChatEvidence0638Tests(unittest.TestCase):
    def test_all_verified_masks_and_reject_damage(self):
        for i,kind,row in rows():
            with self.subTest(row=i):
                reader=recognise_small_shot if kind=='shot' else recognise_wisdom_chain
                self.assertTrue(reader(row))
                self.assertFalse(reader(row[:,26:]))
                changed=row.copy();changed[:,70:75]=0
                self.assertFalse(reader(changed))
                self.assertFalse(reader(np.zeros_like(row)))
                self.assertFalse(reader(row[:,:,[2,0,1]]))

    def test_pipeline_replays_all_eleven_failed_rows(self):
        for i,kind,row in rows():
            if i==12:continue  # already accepted in the actual archive
            with self.subTest(row=i):
                reads=ITEM_READS[i] if kind=='item' else SHOT_READS.get(i,DEFAULT_READS)
                with patch('tracker.single_ocr',side_effect=reads):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                expected='You have obtained Necklace of Wisdom Chain.' if kind=='item' else 'Use Soulshot: No Grade.'
                self.assertEqual(len(result),1)
                self.assertIn(result[0][0],('line','template_line'))
                self.assertEqual(result[0][1],expected)

    def test_other_item_and_quantity_conflicts_not_overridden(self):
        row=next(row for i,kind,row in rows() if kind=='item')
        for bad in ('You have obtained Necklace of Magic Chain.','You have obtained 2 Necklace of Wisdom Chain.','You have obtained 129 Adena.'):
            self.assertIsNone(recover_wisdom_chain(row,[ITEM_READS[8][0],ITEM_READS[8][1],bad]))
        self.assertIsNone(recover_wisdom_chain(row,['You haye obtained Necklace of Yisdom Chain.']*3))

    def test_verified_shot_never_overrides_other_valid_consumable(self):
        row=next(row for i,kind,row in rows() if i==7)
        for other in ('Use Soulshot: D Grade.','Use Spiritshot: No Grade.','Use Healing Potion.'):
            with self.subTest(other=other),patch('tracker.single_ocr',side_effect=[SHOT_READS[7][0],other,SHOT_READS[7][2]]):
                result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))
                self.assertEqual(result[0][0],'uncertain:consumable')

    def test_observed_misspelled_name_requires_verified_pixels(self):
        row=next(row for i,kind,row in rows() if i==7)
        with patch('tracker.recognise_small_shot',return_value=False),patch('tracker.single_ocr',side_effect=SHOT_READS[7]):
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))
        self.assertEqual(result[0][0],'uncertain:consumable')
