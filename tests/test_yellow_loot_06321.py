"""Native 0.63.21 yellow loot: reusable glyphs and bounded prefix recovery."""
import base64
import unittest
import zlib
from unittest.mock import patch

import numpy as np
from chat_style import CUSTOM_COLOURS
from shared_item import item_candidate,corroborated,corroborated_spelling
from tracker import configured_ocr_rows
from review import ReviewQueue,candidates
from tracker import parse,xp_numeric_candidate

FIXTURES=(
("Wolf Pelt",
"eJxjYBiugCOBgQnGduRoUGZvUMGllEmBgRHGVnBxEGJKEMKllHHhEYcNT9QZHh6NKPigqtx9ULj7AC61gZMUXDjVHE4IKaV0CE1WaehWacClVKBVQIkHqFxSUMmF05HLwVPIAae/nDoEjTw/2KV0zFdi0mhVsPmpgEspi6ILx0SJBgElFw9BxhanCQIOE3ApZZJUYvHoSeARVFLjaDhm5MFh4IHLsYzsvEzKbnLMxyYKPj6QzKfCwq+M07EDDAATMyr0",
"eJxjYBiugIOBgQnGduRgUGZvUMGllEmBgRHGVnBxEGJKEMKllFHxiMOGJ+oMD49GFHxQUe4+KNx9AJfaQCEFF04Vhw4hJZcOockqDV0qDbiUCrQKKLFMAioXVHLhdORy8BRywOkvpw5BI88Pdikd85WYNFoVLH4q4FLKoujCMVGiQUDJxUOQscVpgoDDBFxKmSSVWDx6HDgElVQ4Go4ZeXAoeOByLCM7L5OymxzzsYmCjx2S+FRY+JVxOnaAAQCMwSfd"),
("Wolf Pelt",
"eJxjYBiugCOBgQnGduRoUGZvUMGllEmBgRHGVnBxEGJKEMKllHHhEYcNT9QZHh6NKPigqtx9ULj7AC61gZMUXDjVHE4IKaWcEJqs0tCt0oBLqUCrgBIPULmkoJILpyeXg6+QA05/OXUIGnl+sEvpmK/EpNGqYPNTAZdSFkUXjokSDQJKLh6CjC1OEwQcJuBSyiSpxuLRk8AjqKTG0XDMyIPDwAOXYxnZeZmU3eSYj00UfHwgmV+FhV8Zp2MHGAAAhEwrRQ==",
"eJxjYBiugEOBgQnGduRgUGZvUMGllEmBgRHGVnBxEGJKEMKllFHxiMOGJ+oMD49GFHxQUe4+KNx9AJfawEkKLpwqDh1CSi4dQpNVGrpUGnApFWgVUGIBKRdUcuF05HLwFHLA6S+nDkEjzw92KR3zlZg0WhUsfirgUsqi6MIxUaJBQMnFQ5CxxWmCgMMEXEqZJJVYPHocOASVVDgajhl5cCh44HIsIzsvk7KbHPOxiYKPDyTxqbDwK+N07AADAN0wKP0="),
("Leather Shield",
"eJxjYBiugCOBgQnGdmhg4GhgYHzCwcSCTSmTAgMjjK3gwMDiwMDIBEJYAOPCIw4bnqgzPDwaUfBBoeD5GosFjUkW/VhdEDhJwYVTzeGEkFLKCYEUTkEjh4ROI48GbEoFWgWUeIDKJQWVXDiUeDomKsi5TFRxwOovpw5BI88Pdikd85VY5I1c/CcwLvKfpIBNKYuiC8dEiQYBJRcPQSYOQSUVDoZAFU4BrEEgqcTi0ZPAI6ikxtHIxjFRmIUlYzJLJ9YgYOdlUnaTYz42UfDxgZ+P3To+MT/x+GSD1V8DDAAzGjQ2",
"eJxjYBiugIOBgQnGdmhg4GhgYHzCwcSCTSmTAgMjjK3gwMDiwMDIBEJYAKPiEYcNT9QZHh6NKPigUPB8jcWCxiSLfqwuCBRScOFUcegQUnLpEHDhFFRySOhU8mjAplSgVUCJZZICSJELhxJLx0QFOZeJKg5Y/eXUIWjk+cEupWO+Eou8kYv/BMZF/pMUsCllUXThmCjRIKDk4iHIxCGopMLBEKjCKYA1CCSVWDx6HMCKGlk4JgqxsGhMYunEGgTsvEzKbnLMxyYKPj7w87FbxyfGIx6fTLD6a4ABAPo9MUA="),
)

def rows():
    for name,lo,hi in FIXTURES:
        row=np.zeros((17,345,3),np.uint8)
        for t,bits in ((180,lo),(255,hi)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),count=17*345).reshape(17,345).astype(bool)
            row[mask]=(t,t,0)
        yield name,row

class YellowLoot06321Tests(unittest.TestCase):
    def test_exact_candidate_and_clipping(self):
        for name,row in rows():
            self.assertEqual(item_candidate(row,'adena'),('You have earned '+name+'.',('implicit',('You',name,1))))
            self.assertIsNone(item_candidate(row[:,30:],'adena'))

    def test_unrelated_wolf_name_conflicts_remain_in_review(self):
        reads=['You have earned Violf Pelt,','You heave earned Volt Pelt,','You hase earned VWiolf Pelt,']
        for name,row in list(rows())[:2]:
            line='You have earned Wolf Pelt.'
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads):
                out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(len(out),1)
            self.assertEqual(out[0][0],'uncertain:item')
            self.assertIn('native pixel candidate: '+line,out[0][1])
            q=ReviewQueue();r=q.add('t',out[0][1],category='item')
            self.assertIn(line,candidates(r,parse,xp_numeric_candidate))

    def test_leather_shield_prefix_recovery(self):
        _,row=list(rows())[-1]
        line='You have earned Leather Shield.'
        reads=['You haye earned Leather Shield.','You heave earned Leather Shield,','You hase earned Leather Shield,']
        candidate=item_candidate(row,'adena')
        self.assertEqual(corroborated(candidate,reads),line)
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',line)])
        self.assertEqual(corroborated(candidate,[reads[0],reads[1],'You have exarned Leather Shield.']),line)
        for bad in ('Other has earned Leather Shield.','You hase earned 2 Leather Shield.','You hase earned Wooden Shield.','You hase earned 10 Adena.'):
            self.assertIsNone(corroborated(candidate,[reads[0],reads[1],bad]))
        explicit=('You have earned 2 Leather Shield.',('explicit',('You','Leather Shield',2)))
        self.assertIsNone(corroborated(explicit,['You hase earned 2 Leather Shield.']*3))

    def test_observed_wolf_spelling_recovery(self):
        # Every captured OCR pass from rows 01–11, in original order.
        sets=(
            ('You have earned Violf Pelt,','You heave earned Volt Pelt,','You hase earned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Yolf Pelt,','You have earned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Wolf Pelt,','You have earned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Yolf Pelt,','You have exarned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Wolf Pelt,','You have exarned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Wolf Pelt,','You have earned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Yolf Pelt,','You have exarned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Wolf Pelt,','You have earned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Yolf Pelt,','You hase earned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Volt Pelt,','You hase earned VWiolf Pelt,'),
            ('You haye earned Violf Pelt,','You heave earned Wolf Pelt,','You have exarned VWiolf Pelt,'),
        )
        line='You have earned Wolf Pelt.'
        for _,row in list(rows())[:2]:
            candidate=item_candidate(row,'adena')
            for i,reads in enumerate(sets):
                expected=None if i in (0,9) else line
                self.assertEqual(corroborated_spelling(candidate,reads),expected)
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads) as ocr:
                    out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(ocr.call_count,3)
                if expected:
                    self.assertEqual(out,[('template_line',line)])
                else:
                    self.assertEqual(out[0][0],'uncertain:item')

    def test_spelling_rule_is_character_based_and_rejects_conflicts(self):
        line='You have obtained Wooden Arrow.'
        candidate=(line,('implicit',('You','Wooden Arrow',1)))
        good=['You have obtained Viooden Arrow.','You have obtained VWiooden Arrow.','You have obtained Yooden Arrow.']
        self.assertEqual(corroborated_spelling(candidate,good),line)
        for bad in ('Other has obtained Viooden Arrow.','You have obtained 2 Viooden Arrow.',
                    'You have obtained Viooden Arroy.','You have obtained 36 Adena.',
                    'You have earned Viooden Arrow.','You have obtained Wooden Bow.',
                    'You have obtained Viooden Arrow 2.',''):
            self.assertIsNone(corroborated_spelling(candidate,[good[0],good[1],bad]))
        self.assertIsNone(corroborated_spelling(candidate,[good[0]]*3))
        self.assertIsNone(corroborated_spelling(candidate,good[:2]))
        explicit=('You have obtained 36 Wooden Arrow.',('explicit',('You','Wooden Arrow',36)))
        self.assertIsNone(corroborated_spelling(explicit,good))
        single=('You have earned Wolf.',('implicit',('You','Wolf',1)))
        self.assertIsNone(corroborated_spelling(single,['You have earned Violf.','You have earned VWiolf.','You have earned Yolf.']))
        other=('Other has obtained Wooden Arrow.',('implicit',('Other','Wooden Arrow',1)))
        self.assertIsNone(corroborated_spelling(other,good))
