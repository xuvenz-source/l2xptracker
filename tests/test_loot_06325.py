"""Exact 0.63.25 loot pixel replay. Training replays, not independent accuracy."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from shared_item import item_candidate,strict_stack_checks
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows,parse
from item_quantity import item_name_review_reason

FIXTURES=[
  [
    2,
    "Hegel has obtained Varnish.",
    19,
    345,
    "eJxjYBiugEWBgUHBAchoYnBgYOJQYGBixKWUSYCBQQConMERiCGqGnAoZeRIfNghJmPBpvtc6GB7o+DRiL4IXMa2cAiocDQqMExw8BRQcOgQUvJQwqW0zqGTicVhAovGApVOJgUGTkEVQVxKFe1cfjIpuTOJBExy+SkgotIx8QQuxwpMUHJoFFJw5NLoVHLo4FJy8RBxwKGUw0GQwaFTQIGTxWUigwuToJIKlwoOpSyKx9oVXDIeSDyc5dEuxcg2UchSCJdjGRhwWUgZOEATU4kEAHidJ/c=",
    "eJxjYBiugEWBgUHBAchoYnBgYOJQYGBixKWUSYCBQQConMERiCGqGnAoZeRIeNghJmPBpvtc6GBzI+PRiL4IXMa2cAiocDQqMAg4eAooOHQIKXko4VJa59DJxOIwgUVjgUonkwIDp6CKIC6linYuP5mU3JhEAia5/BQQUOmY2IHLsQITlBwahRQcuTQ6lRw6uJRcPEQccCjlcBBkcOgUUGBkcZnI4MIkqKTCpYJDKYtiW5uCS8YBiYezPNqkGNkmChkK4XIsAwMuCykDB2hiKpEAAJJ6Jqs="
  ],
  [
    3,
    "You have obtained 3 Iron Ore.",
    19,
    345,
    "eJxjYBiugCOBgQlMK7AwMChU8AGZFTiUMikwMIJoFgEgIcAE0uaEQynjwiMOG56oMzy6V6hjUcHIKPLogOPKA9jVBk5ScOFUczhpwjLRyIWZoeOkgELgBOxKBVoFlHgmKTh1sXlMVGI44OLUIaDRgcNfTh2CRp4fFF0lVfwnMigoKbpwiNRgV8oClJso0SCwqGOSCkeDgKDAIhYuBRxBIKnE4tGTwDPJxVOYxUGCo2ciI6cEdrWM7LxMym5yzP2SSzo+Pqjgc+5oqGjH4a9hCQCLEi5U",
    "eJxjYBiugEOBgQlCszAwKFjwAZkVOJQyKTAwgmgWASAhwATS5oRDKaPiEYcNT9QZHt0r1LGoYGQUeXTAQfMAdrWBkxRcOFUcOkVYJiq5MDN0nBRQCBTArlSgVUCJZZKCUxeTx0QlBgYXpw4BjQ4c/nLqEDTy/KDoKqniP5FBQUnRhUOkBrtSFqDcRIkGgUUdk1Q4GgQEBRaxAL2KPQgklVg8ehx4Jrl4CrE4CHD0TGTkFMCulpGdl0nZTY65X3JJx8cFFXzOHQ0V7ROwGzssAQDreSqc"
  ],
  [
    5,
    "You have obtained Varnish.",
    19,
    345,
    "eJxjYBiugIOBgQlMK7AwMCg0AbEALqVMCgyMIJoFpEIAqhkHUDjisOGJMkPSvUIdiQpBmdCOpw24lAYIKbhwMDhwsrBMZGLhaFRSaVLApVSgVUCJZZKCUxeTx0QlBoaJQo44Hcvh1CEo5PhB0ZVTxX8io5NHp0wHLqUsii4cExkaBBZ1TFLhaFik4tLogkspE6MSi0cPA8MEF08BFgdFISWHRQ44lDIy8zIpO/Ax9kku6ShcIJApqDwRp7+GJQAAPqIkNg==",
    "eJxjYBiugIOBgQlMK7AwMCg0AbEALqVMCgyMIJoFpEIAqhkXOOKw4QEzQ9K9Qh0JCwGZ0I6nDbhUBjApuHAwODCysExkYuFoVFJpUsClVKBVQIllEoNTF5PHBCUGholCjjgdy+HUISjE+EHRlVPFfyIjk0enTAcupSyKLhwTGRoEFnVMUuFoWKTi0uiCSykTgxKLRw/QIS6eAiwOikJKDosccChlZOZlUnbgYeyTXNKRuEAgU1BZEKe/hiUAAPvpIeU="
  ],
  [
    7,
    "Hegel has obtained 5 Animal Bone.",
    19,
    345,
    "eJzd0DFLAzEUB/CXZ/RyN+WOQ47ikIYMN+juUOQVQm2nOrp2c/YDiCfq5bZcBwcnP0qFIn6MdvIzdDN7Mwji4h8eebz8eIQA/NdwBaAoNA9AgMlKIYAcRSnKcBU4jEMxhCocIo9SJhZbd3xyfnT2Vby3DZTXL4u1eD6tIvZRSCMaBZ5mUtFG6KkrOPQYoXe2Q06e12+mw/CS3tj0YF37CB1e2B3qSyyvlnYnMflcatNgOb/fp9Jrago1zupOk2PIZ7mmp8xEtgrKgTqpUm57sAwy43pFqeT7lA8/WmVvNtX2ddoOEnZY2IkfVe42+mEUnf42qz/Z+sN8A9DwMNw=",
    "eJzdkL9KA0EQxmfH1VtT7R6HHMFismxxhfYWQSawhKTSMqVa+RTi+efY6y4pLKx8lBNS+Bim8hnSuX22EMTGD4YZZn58DB/Af5UkAOI4PAADZj0hgB4nUdTxFHGYxBIIKjZlkqhQV5twdHx2cPqVvz/WUCxerteqOSkT7JPSTtUEmuea+BPsLOQSDCbQO25RcierN9di/MQ4f7i3rroEOjr3W7RTLC5Xfqsx+1hZV2Nxcb+L6s5yndNkULWWg0A5N5afBy7hqtgAt5qE9EvwMRIXlsRCy11UjpqG/G1fbl5nzTAT+7mfduMy3CQD4+T2t+r/xPWH+gZrsC6v"
  ],
  [
    8,
    "Hegel has obtained 3 Animal Bone.",
    19,
    345,
    "eJzd0LFKBDEQBuDZbNTsVtmwyCIWcyHFFgqWFofMQdC7Skvb66x9ANkVdbPd5goLKx9F4RAf467yGa4z/aUQxMYfhgyTjyEE4L+GIwBSaO6BgKUNMgA5jlImw1XgMAmVAFbhEEWUJmK+dvuHp7vHX+q9a6C8fp4vxdNRFbEPQhrRIgw0k0gnQk+d4uBZhN7ZXnEaeP1qehVe4o3N0mXtI3R0ZjdMX7DyamE3ku19LrRpWXnZbFM5aGoVTvK61+QSxmeFpsfcRLYKKoB6iRm3HixAbpxHyiTfpnz00aG9WVXrl2l3kCY7yp4P48rdRj+MotPf5u1Ptv4w32k1MCE=",
    "eJzdkL9KA0EQxmfnVl1T7R6HHGIxWba4QnuLIBNYNKliaalWPoXc+efY6y4pLKx8lAgpfI1UPkM6t88WgqTxg2GGmR8fwwfwXyUJgDgOT8CAWU0IoEdJFHU8RRzGsQSQik2ZJCrU7TocnZzvn33nn881FDdvdyvVnpYJ9kVppxoCzVNNTGAnIZdgMIE+coeSe1l9uA7jJ8b5w2xV9Ql0eOE3aK+wuF74jcaDr4V1DRazehvVveUmp/Gg6iwHgXJqLL8OXMJVsQHuNAnp5+BjJC7MiYWW26gcti35h2W5fp+0x5nYy/1lPyrDfTIwTm7/quVOXH+pH7OaLcU="
  ],
  [
    11,
    "You have obtained Necklace of Anguish Chain.",
    19,
    345,
    "eJzdkbFKA0EQhufWKfaCyt5hkUDAzd4WKSzUynLvWOVSGbGx1LxBOguLPUG5SJTbe4IQfIA8QkAfwCcQOWLvI3hJYQ4tFMHGv5hhZj5+mBmA/yoKQBaZIwDvASkb4BhTFgyK+fhDhIMzz8jKwHbAwTkKpwuX5JPvo5rMAug997fq5+x6Nd/bnjZejs5m8asxk+KkQnZ9rikoF9ESrCkTEmBE8dSXl1xpV1RQdsUE5hDdkDgTKGOecMNGRA/8kHGBtrpXlHp++Nbad+WhJcezus4uaHdT6EEzZZ4fmyWKLU0tGDZOc0kTl9RKY2xTT+hEU2qlqpzAERgPATLdYaiGgDkHkNC2Qo0Jxrlcos7KGgnUunPXuE/7o6i52356MD3cOLgNLBRBx//Bc9S3xG80/RPXL3oHsAxAvA==",
    "eJzdkTFOwzAUhp/dNzhVkZyIIZ1wHQ8dGICpoxsZlE4UsTBCb8DO4CCBUlRQkxNUFQfoESqVA3ACVEVl5wgkHWgEAwiJhX94T37+9Ov9NsB/FQOg6y4QQIRAiwEQa4sDh7y8/hAVQMqOvCh8HwiWKIi1S/zJ90nPljUYvFzu+h1+28g6e/Pm8uR8Fb1aO8vPKmSfCsNAE8SUYl3bLgUOGhJPXQttHFlB+Q2XmEF4R6OxRMVELCyfgBl6XS4kptVcYeJ65K116KjjlJ6ufDO+Yv0daYZ+wl0vshsUW4alYPk0yRSLHVpXkcA2c6WJDWOp0pUnAInRqFjE9DjqEWBWpEdgqdRTilGmNiipbdFAN8hD8zG5mIT+Qft5AQPcProPXMiDnveDz9HfEr/R/E9cv+gdCmE9YA=="
  ]
]
READS={
    2:['Hegel has obtained Yarnish.','Hegel has obtained Varnish,','Hegel has obtained ¥arnish.'],
    3:['You have obtained 3 Iron Cre,','You heave obtained 3 Iron Cre,','You have obtained = Iron Gre,'],
    5:['You haye obtained Yarnish.','You heave obtained Varnish,','You hase obtained Yarnish.'],
    7:['Hegel has obtained S Animal Bone,','Hegel has obtained 5 Animal Bone,','Hegel has obtained S Animal Bone,'],
    8:['Hegel has obtained 3 Animal Bone,','Hegel has obtained 2 Animal Bone,','Hegel has obtained 3 Animal Bone,'],
    11:['You have obtained Hecklace of Anguish Chain.','YOU have obtained Necklace of Anguish Chain,','You have obtained Hecklace of Anguish Chain.']
}

def rows():
    for i,line,h,w,lo,hi in FIXTURES:
        kind='adena' if i==3 else 'item'
        row=np.zeros((h,w,3),np.uint8)
        for t,bits in zip((180,255) if kind=='adena' else (230,250),(lo,hi)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[mask]=(t,t,0) if kind=='adena' else (0,t,0)
        yield i,line,kind,row

class Loot06325Tests(unittest.TestCase):
    def test_native_candidates_never_misspell_or_invent_quantity(self):
        decoded=0
        for i,line,kind,row in rows():
            with self.subTest(i=i):
                candidate=item_candidate(row,kind)
                if candidate is not None:
                    self.assertEqual(candidate[0],line)
                    decoded+=1
                if i==3:
                    self.assertIsNotNone(candidate)
                    self.assertEqual(strict_stack_checks(row,kind,candidate)[1],3)
                damaged=row.copy();damaged[0,100]=(255,255,0) if kind=='adena' else (0,255,0)
                self.assertIsNone(item_candidate(damaged,kind))
        print('0.63.25 training replay: exact candidate',decoded,'/ 6')
        self.assertEqual(decoded,6)

    def test_actual_ocr_conflicts_never_emit_wrong_event(self):
        for i,line,kind,row in rows():
            with self.subTest(i=i),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=READS[i]) as ocr:
                out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(out),1)
                if i in (3,7,8):
                    self.assertEqual(out[0][0],'uncertain:item')
                elif out[0][0] in ('line','template_line'):
                    self.assertEqual(parse(out[0][1]),parse(line))
                self.assertEqual(ocr.call_count,3)

    def test_observed_consensus_typos_quarantined(self):
        for name in ('Yarnish','Hecklace of Anguish Chain','S Animal Bone','Iron Gre'):
            self.assertIsNotNone(item_name_review_reason(parse('Hegel has obtained '+name+'.')))
        for name in ('Varnish','Necklace of Anguish Chain','5 Animal Bone','3 Iron Ore'):
            self.assertIsNone(item_name_review_reason(parse('Hegel has obtained '+name+'.')))

    def test_adena_ocr_consensus_pixel_conflict_is_review_only(self):
        # Reuse the yellow mask solely for routing. Mock both recognition
        # engines: these are policy tests, not replay of 86/93 Adena pixels.
        row=next(row for i,_,_,row in rows() if i==3)
        line='You have earned 86 Adena.'
        for candidate,templates,expected,calls in (
            ((93,),True,'uncertain:adena',3),
            ((86,),True,'line',2),
            (None,True,'line',2),
            ((93,),False,'line',2),
        ):
            with self.subTest(candidate=candidate,templates=templates), \
                    patch('tracker.tahoma_active',return_value=True), \
                    patch('tracker.recognise_small_reward',return_value=None), \
                    patch('tracker.recognise_numeric',return_value=None), \
                    patch('tracker.recognise_native_chat',return_value=None), \
                    patch('shared_item.item_candidate_details',return_value=(None,'unknown_word')), \
                    patch('chat_glyphs.reward_candidate',return_value=candidate) as pixels, \
                    patch('tracker.compare_chat'), \
                    patch('tracker.recover_adena_digits',return_value=93) as recovery, \
                    patch('tracker.single_ocr',return_value=line) as ocr:
                result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=templates))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],expected)
                self.assertEqual(ocr.call_count,calls)
                self.assertEqual(pixels.call_count,int(templates))
                recovery.assert_not_called()
                if expected=='line':
                    self.assertEqual(result[0][1],line)
                else:
                    self.assertIn(line,result[0][1])
                    self.assertIn('native pixel candidate: 93 Adena',result[0][1])

    def test_partial_stack_reads_verified_yellow_quantity_without_item_name(self):
        from shared_item import partial_stack_claim,_item_masks
        from chat_native import parts
        row=next(row for i,_,_,row in rows() if i==3)
        self.assertEqual(partial_stack_claim(row,'adena'),('You',3))
        low=next(_item_masks(row,'adena'))
        spans=parts(low,4)
        # Replace the final word's pixels with a solid rectangle of the
        # same bounds. The amount/prefix masks are unmodified; this is an
        # adversarial derivative of a training row, not new game evidence.
        damaged=row.copy()
        a,b=spans[-1]
        ys=np.flatnonzero(low.any(1))
        damaged[ys[0]:ys[-1]+1,a:b]=(255,255,0)
        self.assertIsNone(item_candidate(damaged,'adena'))
        self.assertEqual(partial_stack_claim(damaged,'adena'),('You',3))
        damaged[0,100]=(255,255,0)
        self.assertIsNone(partial_stack_claim(damaged,'adena'))
        self.assertIsNone(partial_stack_claim(np.zeros_like(row),'adena'))

    def test_partial_stack_veto_never_authorizes_a_new_loot_claim(self):
        row=next(row for i,_,_,row in rows() if i==3)
        for line,templates,expected,calls in (
            ('You have obtained 8 Iron Ore.',True,'uncertain:item',3),
            ('You have obtained Iron Ore.',True,'uncertain:item',3),
            ('Hegel has obtained 3 Iron Ore.',True,'uncertain:item',3),
            ('You have obtained 3 Iron Ore.',True,'line',3),
            ('You have obtained 8 Iron Ore.',False,'line',3),
        ):
            with self.subTest(line=line,templates=templates), \
                    patch('tracker.tahoma_active',return_value=True), \
                    patch('tracker.recognise_small_reward',return_value=None), \
                    patch('tracker.recognise_numeric',return_value=None), \
                    patch('tracker.recognise_native_chat',return_value=None), \
                    patch('shared_item.item_candidate_details',return_value=(None,'unknown_word')), \
                    patch('tracker.compare_chat'), \
                    patch('tracker.single_ocr',return_value=line) as ocr:
                result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=templates))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],expected)
                self.assertEqual(ocr.call_count,calls)
                if expected=='line':
                    self.assertEqual(result[0][1],line)
                else:
                    self.assertIn(line,result[0][1])
                    self.assertIn('native partial stack: You, quantity 3',result[0][1])

    def test_partial_name_words_survive_unreadable_last_word(self):
        from shared_item import partial_item_fields,partial_item_conflict,_item_masks
        from chat_native import parts
        row=next(row for i,_,_,row in rows() if i==3)
        low=next(_item_masks(row,'adena'))
        a,b=parts(low,4)[-1]
        ys=np.flatnonzero(low.any(1))
        damaged=row.copy()
        damaged[ys[0]:ys[-1]+1,a:b]=(255,255,0)
        self.assertIsNone(item_candidate(damaged,'adena'))
        fields=partial_item_fields(damaged,'adena')
        self.assertEqual(fields,('You',3,('Iron',None)))
        self.assertEqual(partial_item_conflict(fields,parse('You have obtained 3 Steel Ore.')),'name')
        self.assertIsNone(partial_item_conflict(fields,parse('You have obtained 3 Iron Cre.')))
        self.assertIsNone(partial_item_conflict(fields,parse('You have obtained 3 Iron Ore Fragment.')))
        self.assertEqual(partial_item_conflict(fields,parse('Hegel has obtained 3 Iron Ore.')),'recipient')
        self.assertEqual(partial_item_conflict(fields,parse('You have obtained 8 Iron Ore.')),'quantity')

    def test_partial_name_conflict_preserves_all_reads(self):
        row=next(row for i,_,_,row in rows() if i==3)
        line='You have obtained 3 Steel Ore.'
        with patch('tracker.tahoma_active',return_value=True), \
                patch('tracker.recognise_small_reward',return_value=None), \
                patch('tracker.recognise_numeric',return_value=None), \
                patch('tracker.recognise_native_chat',return_value=None), \
                patch('shared_item.item_candidate_details',return_value=(None,'unknown_word')), \
                patch('shared_item.partial_item_fields',return_value=('You',3,('Iron',None))), \
                patch('tracker.compare_chat'), \
                patch('tracker.single_ocr',return_value=line) as ocr:
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0][0],'uncertain:item')
        self.assertEqual(ocr.call_count,3)
        self.assertIn('native partial words: Iron ?',result[0][1])
        self.assertEqual(result[0][1].count(line),3)

    def test_partial_singular_recipient_does_not_infer_quantity(self):
        from shared_item import partial_item_conflict
        fields=('Hegel',None,('Animal',None))
        self.assertEqual(partial_item_conflict(fields,parse('You have obtained Animal Bone.')),'recipient')
        self.assertIsNone(partial_item_conflict(fields,parse('Hegel has obtained 5 Animal Bone.')))
        self.assertEqual(partial_item_conflict(fields,parse('Hegel has obtained Animal Skin Fragment.')) ,None)

    def test_partial_character_prefix_rejects_ambiguous_group_boundaries(self):
        from paired_glyphs import partial_word_prefix
        # Synthetic geometry for segmentation policy only; not game glyphs.
        mask=np.zeros((9,8),dtype=bool)
        mask[1:5,0:2]=True
        mask[2:8,3:5]=True
        mask[0:9,6:8]=True
        def key(a,b):
            return np.packbits(mask[:,a:b]).tobytes()
        index={2:{key(0,2):{'O'},key(3,5):{'r'}}}
        with patch('paired_glyphs.profile_index',return_value=index):
            self.assertEqual(partial_word_prefix(mask,mask,'adena'),'Or')
            self.assertIsNone(partial_word_prefix(mask[:,:5],mask[:,:5],'adena'))
            self.assertIsNone(partial_word_prefix(mask[:,3:],mask[:,3:],'adena'))
            self.assertIsNone(partial_word_prefix(mask,~mask,'adena'))
        ambiguous={**index,5:{key(0,5):{'Or'}}}
        with patch('paired_glyphs.profile_index',return_value=ambiguous):
            self.assertIsNone(partial_word_prefix(mask,mask,'adena'))
        conflicting={2:{key(0,2):{'O','C'},key(3,5):{'r'}}}
        with patch('paired_glyphs.profile_index',side_effect=[index,conflicting]):
            self.assertIsNone(partial_word_prefix(mask,mask,'adena'))

    def test_partial_character_conflicts_are_not_spelling_corrections(self):
        from shared_item import partial_item_conflict
        fields=('You',3,('Iron','Or?'))
        for name,expected in (
            ('Iron Cre','character'),('Iron Ore',None),('Iron O',None),
            ('Iron Or',None),
            ('Iron Ore Fragment',None),('Steel Ore','name'),
        ):
            self.assertEqual(partial_item_conflict(fields,parse('You have obtained 3 '+name+'.')),expected)
        row=next(row for i,_,_,row in rows() if i==3)
        line='You have obtained 3 Iron Cne.'
        with patch('tracker.tahoma_active',return_value=True), \
                patch('tracker.recognise_small_reward',return_value=None), \
                patch('tracker.recognise_numeric',return_value=None), \
                patch('tracker.recognise_native_chat',return_value=None), \
                patch('shared_item.item_candidate_details',return_value=(None,'unknown_word')), \
                patch('shared_item.partial_item_fields',return_value=fields), \
                patch('tracker.compare_chat'), \
                patch('tracker.single_ocr',return_value=line) as ocr:
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0][0],'uncertain:item')
        self.assertEqual(ocr.call_count,3)
        self.assertIn('native partial words: Iron Or?',result[0][1])
        self.assertEqual(result[0][1].count(line),3)

    def test_partial_character_anchors_both_ends_and_terminal_period(self):
        from paired_glyphs import partial_word_prefix,partial_word_suffix,partial_word_pattern
        # Synthetic masks isolate segmentation policy, not native accuracy.
        mask=np.zeros((9,16),dtype=bool)
        for i,(y0,y1) in enumerate(((1,5),(2,8),(0,9),(0,6),(3,7))):
            mask[y0:y1,i*3:i*3+2]=True
        mask[8,15]=True
        def key(a,b):
            return np.packbits(mask[:,a:b]).tobytes()
        index={2:{key(0,2):{'V'},key(3,5):{'a'},key(9,11):{'s'},key(12,14):{'h'}},
               1:{key(15,16):{'.'}}}
        with patch('paired_glyphs.profile_index',return_value=index):
            self.assertEqual(partial_word_prefix(mask,mask,'item'),'Va')
            self.assertEqual(partial_word_suffix(mask,mask,'item',terminal=True),'sh')
            self.assertEqual(partial_word_pattern(mask,mask,'item',terminal=True),'Va?sh')
            self.assertEqual(partial_word_pattern(mask[:,:14],mask[:,:14],'item'),'Va?sh')
            self.assertIsNone(partial_word_suffix(mask[:,:14],mask[:,:14],'item',terminal=True))
            self.assertIsNone(partial_word_suffix(mask,mask,'item'))
        with patch('paired_glyphs._partial_word_anchor',side_effect=[('Var',9),('rish',6)]):
            self.assertIsNone(partial_word_pattern(mask,mask,'item'))
        # Ambiguous right-hand segmentation must not supply a suffix.
        ambiguous={**index,5:{key(9,14):{'sh'}}}
        with patch('paired_glyphs.profile_index',return_value=ambiguous):
            self.assertIsNone(partial_word_suffix(mask,mask,'item',terminal=True))

    def test_partial_suffix_and_two_ended_patterns_are_review_only(self):
        from shared_item import partial_item_conflict
        for pattern,name,expected in (
            ('?ish','Varnish',None),('?ish','Varnest','character'),
            ('Va?sh','Varnish',None),('Va?sh','Yarnish','character'),
            ('Va?sh','Varnest','character'),('Va?sh','Var',None),
            ('Va?sh','Vash',None),('Va?sh','Varnish Fragment',None),
            ('Va?sh','Va-sh',None),
        ):
            with self.subTest(pattern=pattern,name=name):
                self.assertEqual(partial_item_conflict(('You',None,(pattern,)),
                    parse('You have obtained '+name+'.')),expected)

    def test_suffix_only_first_word_retains_evidence_without_inventing_amount(self):
        from shared_item import partial_item_fields,partial_item_conflict
        from chat_glyphs import decode_word
        row=next(row for i,_,_,row in rows() if i==5)
        def abstain_name(mask):
            word=decode_word(mask)
            return None if word=='Varnish.' else word
        # Use a known green fixture to exercise field routing, with an
        # artificial word abstention and suffix result, not new training.
        with patch('shared_item.decode_word',side_effect=abstain_name), \
                patch('paired_glyphs.partial_word_pattern',return_value='?ish') as anchors:
            fields=partial_item_fields(row,'item')
        self.assertEqual(fields,('You',None,('?ish',)))
        anchors.assert_called_once()
        self.assertTrue(anchors.call_args.kwargs['terminal'])
        self.assertIsNone(partial_item_conflict(fields,parse('You have obtained 5 Varnish.')))
        self.assertEqual(partial_item_conflict(fields,parse('You have obtained Varnest.')),'character')

    def test_partial_adena_digit_anchors_and_cash_context(self):
        from paired_glyphs import partial_word_pattern
        from shared_item import partial_adena_pattern,partial_amount_conflict
        mask=np.zeros((9,8),dtype=bool)
        mask[1:5,0:2]=True
        mask[0:9,3:5]=True
        mask[2:8,6:8]=True
        def key(a,b):return np.packbits(mask[:,a:b]).tobytes()
        index={2:{key(0,2):{'8'},key(6,8):{'6'}}}
        with patch('paired_glyphs.profile_index',return_value=index):
            self.assertEqual(partial_word_pattern(mask,mask,'adena',digits=True),'8?6')
            self.assertIsNone(partial_word_pattern(mask,mask,'adena'))
        for value,expected in ((836,False),(936,True),(837,True),(86,False),(8,False)):
            self.assertEqual(partial_amount_conflict('8?6',value),expected)
        for pattern in (None,'?','8??6','a?6','86'):
            self.assertFalse(partial_amount_conflict(pattern,936))
        row=next(row for i,_,_,row in rows() if i==3)
        self.assertIsNone(partial_adena_pattern(row))
        # Mock layout and exact word reads to isolate cash-context policy.
        spans=[(i,i+1) for i in range(5)]
        body=np.zeros((9,5),dtype=bool)
        layout=(body,body,spans,['You','have','earned','1','Adena.'])
        for suffix,expected in (('Adena.','8?6'),('Ore.',None)):
            words=['You','have','earned',suffix]
            with patch('shared_item._strict_layout',return_value=layout), \
                    patch('shared_item.decode_word',side_effect=[word for word in words for _ in range(2)]), \
                    patch('paired_glyphs.partial_word_pattern',return_value='8?6'):
                self.assertEqual(partial_adena_pattern(row),expected)

    def test_partial_adena_conflict_is_not_a_native_amount_suggestion(self):
        row=next(row for i,_,_,row in rows() if i==3)
        line='You have earned 93 Adena.'
        with patch('tracker.tahoma_active',return_value=True), \
                patch('tracker.recognise_small_reward',return_value=None), \
                patch('tracker.recognise_numeric',return_value=None), \
                patch('tracker.recognise_native_chat',return_value=None), \
                patch('shared_item.item_candidate_details',return_value=(None,'unknown_word')), \
                patch('chat_glyphs.reward_candidate',return_value=None), \
                patch('shared_item.partial_adena_pattern',return_value='8?'), \
                patch('tracker.compare_chat'), \
                patch('tracker.recover_adena_digits') as recovery, \
                patch('tracker.single_ocr',return_value=line) as ocr:
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0][0],'uncertain:adena')
        self.assertEqual(ocr.call_count,3)
        self.assertIn('native partial amount: 8? Adena',result[0][1])
        self.assertNotIn('native pixel candidate:',result[0][1])
        recovery.assert_not_called()

    def test_disjoint_threshold_labels_cannot_be_bypassed_by_shorter_anchor(self):
        from paired_glyphs import partial_word_prefix
        mask=np.zeros((9,8),dtype=bool)
        mask[1:5,0:2]=True
        mask[2:8,3:5]=True
        mask[:,6:8]=True
        def key(a,b):return np.packbits(mask[:,a:b]).tobytes()
        common={key(0,2):{'O'},key(3,5):{'r'}}
        low={2:common,5:{key(0,5):{'Or'}}}
        high={2:common,5:{key(0,5):{'Cr'}}}
        with patch('paired_glyphs.profile_index',side_effect=[low,high]):
            self.assertIsNone(partial_word_prefix(mask,mask,'adena'))

    def test_normalized_glyph_audit_reports_conflicts_and_unique_digits(self):
        from chat_glyphs import normalized_ambiguity_summary
        index={2:{b'a':{'6','8'},b'b':{'8'},b'c':{'O','C'},b'd':{'3'}}}
        with patch('chat_glyphs.glyph_index',return_value=index), \
                patch('paired_glyphs.profile_index',return_value=index):
            audit=normalized_ambiguity_summary()
        pooled=audit['pooled']['9']
        self.assertEqual(pooled['conflicting_shapes'],2)
        self.assertEqual(pooled['conflict_groups'],{'6 / 8':1,'C / O':1})
        self.assertEqual(pooled['unique_digit_labels'],['3','8'])
        self.assertIn('6',pooled['missing_unique_digits'])
        self.assertEqual(audit['paired_profiles']['adena']['12']['195'],pooled)

    def test_partial_conflict_review_does_not_prefill_disputed_claim(self):
        from review import Review,review_fields
        from tracker import xp_numeric_candidate
        line='You have earned 93 Adena.'
        review=Review(1,'now',line+' [colour OCR: '+line+' | native partial amount: 8? Adena]',category='adena')
        fields=review_fields(review,parse,xp_numeric_candidate)
        self.assertEqual(fields['adena'],'')
        self.assertEqual(fields['who'],'You')
        self.assertEqual(fields['options'],[line])
        item='You have obtained 3 Iron Cne.'
        review=Review(2,'now',item+' [colour OCR: '+item+' | native partial stack: You, quantity 3 | native partial words: Iron Or?]',category='item')
        fields=review_fields(review,parse,xp_numeric_candidate)
        self.assertEqual(fields['full'],'')
        self.assertEqual(fields['options'],[item])
        ordinary=Review(3,'now',item+' [colour OCR: '+item+']',category='item')
        self.assertEqual(review_fields(ordinary,parse,xp_numeric_candidate)['full'],item)
