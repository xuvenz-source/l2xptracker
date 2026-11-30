"""v0.63.9 glyph-only fixtures from three reviewed chat lines."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import recognise_small_shot,recognise_wisdom_chain,recognise_wisdom_necklace
from tracker import configured_ocr_rows,recover_wisdom_chain,recover_wisdom_necklace
from chat_style import CUSTOM_COLOURS

DATA='eNq1lc2SmzAQhN/FZw49owGGZ3HtAWu1VanKzyHJ+6dHMjbrdTbGdqiCAkk9SK2PZr+Xbpd/fP/5+9t8+Fp23X5vnVo3dZL6bucGHpJ5UQivfB50aYKzzdtN7dN2m21pokRFcoqbbOal95SyUzVEQStSxE2N/dSaTwp3UT5NbIiCcXU3Vw5370VN2M8XUMXBxUIlLFhGTqnHrDYqu/j6ydyE3TZJKlEzpjQLpxFnH7Ob4ArKqYil1dVGQY5t00gxBXarcY4JIwqSJ7xqmgQ5cXYqjpQt2eCj7l66f/pnT/IP4R/W/qH5h+Yf3vuHT/zD4p+Ef8OD/qH5h+Yf1v4NyIt/svKPawj/hg3++ZP8m5/lX37UPzzFvxc6qN3uy6/yLT7m1GmimdTTzFpcsRyxJmtN9ZvW5llzN9Z9HGv2UYerOj6pnsd6TFJz4iozax7GKdsBg5Q666TcD66BiTI6HbMxwuCQwid+XCxk3lKBu2DxPSr6Ggq8b5vPjl5rNrA/drVvuiku6nPoJqkPFmVYI/IFc3gbOg466zg4laqT0L2Fbh4z7Q4u3qou3BgvdFbBC12UmOoMBlKj8e7K6MyTo+ZF19ZnNrS4qa/2pgt7CUzbhsi8HLpYHxu58RyVuB+FPUWmme2jzOEnYVB/pZ8eu0JW6Sfhpi4+qhs5sP/CAU4cYM0BrnHALRtx4kDafrZKCwdYOMCRAxw5iFEXHODMARoHWDio+4KrHOAGDnATB/o5B7LiABcc4MQBzhzggoN85mBoHPjCwfFPvebgpcbrKRzsCMWAbeFgKygwLrF8d0oIHooLgQwSI8+5gXe5gb/lBpbciPfaIwFyUWB7kojIusB2lOo/5LZs0Y/Z4lxZLXBvyDg5EJljrsd/+C1kfRo3TyTrzgBak3VnEl0ha1skfSBrazY9kax70uo6WRti6x1ZPP4Av+ysKw=='
READS={
    1:['Use Soulshot: Ao Grade,','Use Soulshet: No Grade,','Use Soulshot: Heo Grade,'],
    2:['You haye obtained Necklace of Wisdom.','You heave obtained Necklace of Wisdom,','You have obtained Hecklace of Wisdom,'],
    4:['You haye obtained Necklace of Yisdom Chain.','You heave obtained Necklace of Wisdom Chain,','You have obtained Necklace of Wisdom Chain.'],
}
EXPECTED={1:'Use Soulshot: No Grade.',2:'You have obtained Necklace of Wisdom.',4:'You have obtained Necklace of Wisdom Chain.'}

def rows():
    for i,kind,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((16,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(230,250,255) if kind=='consumable' else (230,250)):
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][mask]=(0,170,level) if kind=='consumable' else (0,level,0)
        yield i,row

class ChatEvidence0639Tests(unittest.TestCase):
    def test_pipeline_replays_three_reviewed_lines(self):
        for i,row in rows():
            with self.subTest(row=i),patch('tracker.single_ocr',side_effect=READS[i]):
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',EXPECTED[i])])

    def test_necklace_and_chain_masks_are_not_interchangeable(self):
        samples=dict(rows())
        self.assertTrue(recognise_wisdom_necklace(samples[2]))
        self.assertFalse(recognise_wisdom_chain(samples[2]))
        self.assertTrue(recognise_wisdom_chain(samples[4]))
        self.assertFalse(recognise_wisdom_necklace(samples[4]))
        self.assertIsNone(recover_wisdom_chain(samples[2],READS[4]))
        self.assertIsNone(recover_wisdom_necklace(samples[4],READS[2]))
        self.assertIsNone(recover_wisdom_necklace(samples[2],READS[2][:2]+[EXPECTED[4]]))
        self.assertIsNone(recover_wisdom_necklace(samples[2],READS[2][:2]+['You have obtained 2 Necklace of Wisdom.']))

    def test_soulshet_alias_needs_pixels_and_cannot_override_real_grade(self):
        row=dict(rows())[1]
        self.assertTrue(recognise_small_shot(row))
        with patch('tracker.recognise_small_shot',return_value=False),patch('tracker.single_ocr',side_effect=READS[1]):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))[0][0],'uncertain:consumable')
        with patch('tracker.single_ocr',side_effect=[READS[1][0],'Use Soulshot: D Grade.',READS[1][2]]):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))[0][0],'uncertain:consumable')
