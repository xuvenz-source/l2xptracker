"""Native item-drop evidence from final v0.63.14 test, glyph masks only."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import recognise_blue_diamond_recipe,recognise_wisdom_chain,recognise_wisdom_necklace
from tracker import configured_ocr_rows,parse,recover_blue_diamond_pixels,recover_wisdom_chain
from chat_style import CUSTOM_COLOURS

DATA='eNrtlkFu6zAMRO/StRdDSpboswRduKp7/yP8IRXXbpykAX4LFEUNBFEkkqLFeVROpzKcTuOgaRAd1MrwZPBHsT7GYe5T1ddizKH1r7wZSsxZdxXpk+uqvg/tvNStwlo2OxoW3dtbor22NMEaxF7q1PILiizIOaFw3JTDSdCYW65SCtpo1RiUo0mTJS7N0JxhJpGUePhJ6QifUZ+IxTASjD7IYFDF6FZ69mTQkZOcCm81j2uT8EeFTcg2qx9LzGTxEKKSs7tPvitnLTwl0pkUb1ya1TxgbbTTtGR6vzFLz8KXR/F0uLN7zrRKWD17OozlZWI66ulEgr4l0/GSqW/tp2P7dOgy07MXOF6cq37qnqf5+/mRuGdU6Xw6zGrS8+n4NsWLlWMDFirhlZsnmi0s1iLTzL2qzMwhWckLFpeRvXKZ2incEC3n4i9S0WxOrOmyaerGo/iax74mzIPpPD0PX4YavgM1vKOGPWr4BLV0QA071PAYarKhhiNq2FBDR23VdqCGA2pYUcOGGn4Iatihhg+o4RZq8gE1XKDWNtRKRw2OWjuj1g6olRW19mtReyZs03q3TYMW3OXtAgSx7FJcbatgLdwhwHWS+Et1s7WVwzu3mYolKop1S0CpplmJ2EKjRCFIEbdUi0vJNRcyZAYaEru4p1xHOmpYcZ2Tvm9Y3rzAcleoRfsXvzElLisaXQnAcVoigHiAtyMvwUOuuwCyD3ANJCUZGkQ7kjM/tJq3ANoD9DPIAUSk6NO4uI2CJbHmAeIMvB3GVnevKWlJ1alJ5kXlnxpWYeYXA1S+wuy5vrfyz5WVL5WF71HWneZ9UBaPqOKoLOnC6LEPysLW0Fdl4ZayLvp1r2tXVtQV95WFB5SF71GW7JSFa8paq7AqC7eUdejKXoWuLPSiXleWdy7Bf7Qu/PTWhb/W9de6/lrXb2xdz/8AQr1iNQ=='
RECIPE=['You have obtained Recipe: Blue Ciamond Necklace.',
        'YOu have obtained Recipe: Blue Giamiond Necklace,',
        'You have obtained Recipe: Blue Ciameond Weacklace,']
CHAIN=['You haye obtained Necklace of Yisdom Chain.',
       'You heave obtained Necklace of Wisdom Chain,',
       'You have obtained Necklace of Wisdom Chain.']

def rows():
    for index,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((19,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(230,250)):
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][m]=(0,level,0)
        yield index,row

class ItemDropEvidenceTests(unittest.TestCase):
    def test_native_item_rows_recover_exact_names(self):
        for index,row in rows():
            with self.subTest(index=index):
                recipe=index==6
                name='Recipe: Blue Diamond Necklace' if recipe else 'Necklace of Wisdom Chain'
                expected='You have obtained '+name+'.'
                self.assertEqual(recognise_blue_diamond_recipe(row),recipe)
                self.assertEqual(recognise_wisdom_chain(row),not recipe)
                self.assertFalse(recognise_wisdom_necklace(row))
                with patch('tracker.single_ocr',side_effect=RECIPE if recipe else CHAIN):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(result,[('template_line',expected)])
                self.assertEqual(parse(result[0][1]),parse(expected))
                self.assertIsNotNone(parse(expected))

    def test_recipe_does_not_infer_another_item_or_quantity(self):
        row=dict(rows())[6]
        self.assertEqual(recover_blue_diamond_pixels(row,RECIPE),'You have obtained Recipe: Blue Diamond Necklace.')
        for conflict in ('You have obtained 2 Recipe: Blue Diamond Necklace.',
                         'You have obtained Blue Diamond Necklace.',
                         'You have obtained Recipe: Blue Diamond Ring.',
                         'You have obtained Recipe: Blue Diamond Necklace Chain.'):
            self.assertIsNone(recover_blue_diamond_pixels(row,[RECIPE[0],RECIPE[1],conflict]))
        self.assertIsNone(recover_blue_diamond_pixels(row[:,26:],RECIPE))
        self.assertIsNone(recover_blue_diamond_pixels(np.zeros_like(row),RECIPE))

    def test_chain_is_not_necklace_and_no_clipping(self):
        for index,row in rows():
            if index==6:continue
            self.assertEqual(recover_wisdom_chain(row,CHAIN),'You have obtained Necklace of Wisdom Chain.')
            self.assertIsNone(recover_wisdom_chain(row,CHAIN[:2]+['You have obtained Necklace of Wisdom.']))
            self.assertIsNone(recover_wisdom_chain(row,CHAIN[:2]+['You have obtained 2 Necklace of Wisdom Chain.']))
            self.assertIsNone(recover_wisdom_chain(row[:,26:],CHAIN))
            self.assertIsNone(recover_blue_diamond_pixels(row,RECIPE))
