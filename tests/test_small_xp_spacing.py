"""v0.63.11 native Small-font XP glyph replay; no background retained."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import colour_mask,parts
from small_reward import recognise,recognise_small_xp_mask,small_xp_library
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS

DATA='eJztl02OgzAMhe/SNYvnxCXmLIhFldL7H2HshHYYic40La1aJpH4kfHnBPP0RPreNX2/b5xvyDUO0uwENhx+DEkhLx6jXkMOst4yMAYwLzBTiEUIzvGZaREzJ570QfQdJFppGpk7bmk0hgnEWnbUhJyvBztBZ8UMt9J6VgaU5zEmKkNuyk8MQfaZ6VxKc8akCETYzlqHLJrXFbXCxDgWry98Zk7GwFt61B503wyFC5NCOu98njTIljabh2ye/D7MrfWG022HiRGkvs0ZsPbM46gPbBmjLsbTwSsT6IAQWzqlJuOYEoJmaEto8cMUj+cwu6EpFCAKBYgrAsRFgJgLEL8LkB4RIIoFiNsEiLsFSCsJsP1cAQ4qQa8+yE/1wb9l+DIfxOM+SNUH12XMB8sE+GofpBIflH/lg3EzPsjVB4tlyNUH12O25YOoPoiPE6D5YCjeF68vwzf2wYV9caj/g2sy778v3vb/4EMC3I4PEqoRrqDDaoR3M9UIqxHeOJ5nhMMXTXAQtA=='

def rows():
    for i,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((18,349,3),np.uint8)
        for (y,x,h,w,bits),level in zip(masks,(235,245)):
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][mask]=(level,0,level)
        yield i,row

class SmallXPSpacingTests(unittest.TestCase):
    def test_five_native_rows_at_both_pitches(self):
        for i,row in rows():
            for pitch in (16,18):
                with self.subTest(row=i,pitch=pitch):
                    # Translate the complete glyph area into the new padded row.
                    mask=colour_mask(row,'xp',235)
                    ys=np.flatnonzero(mask.any(1));top=int(ys[0]);bottom=int(ys[-1])+1
                    padded=np.zeros((pitch,row.shape[1],3),np.uint8)
                    padded[2:2+bottom-top]=row[top:bottom]
                    self.assertEqual(recognise(padded,'xp'),(292,11))
                    with patch('tracker.single_ocr',side_effect=AssertionError('verified glyphs should bypass OCR')):
                        self.assertEqual(list(configured_ocr_rows([padded],CUSTOM_COLOURS,use_templates=True)),[('template_line','You have acquired 292 XP and 11 SP.')])

    def test_numeric_glyphs_can_be_reordered_without_fixed_reward_guess(self):
        for threshold in (235,245):
            _,row=next(rows());mask=colour_mask(row,'xp',threshold)
            words=parts(mask,5);a,b=words[3]
            digits=parts(mask[:,a:b],1)
            chunks=[mask[:,a+l:a+r].copy() for l,r in digits]
            changed=mask.copy();changed[:,a:b]=False
            # 292 -> 229, preserve each exact glyph, spacing and total width.
            gap=[digits[1][0]-digits[0][1],digits[2][0]-digits[1][1]]
            x=a
            for j,k in enumerate((0,2,1)):
                chunk=chunks[k];changed[:,x:x+chunk.shape[1]]=chunk
                x+=chunk.shape[1]+(gap[j] if j<2 else 0)
            self.assertEqual(recognise_small_xp_mask(changed,threshold),(229,11))

    def test_incomplete_or_ambiguous_glyph_abstains(self):
        _,row=next(rows());mask=colour_mask(row,'xp',235)
        self.assertIsNone(recognise_small_xp_mask(mask[:,26:],235))
        clipped=mask.copy();clipped[0,23]=True
        self.assertIsNone(recognise_small_xp_mask(clipped,235))
        data={k:set(v) for k,v in small_xp_library(235).items()}
        data.setdefault('d:0',set()).update(data['d:9'])
        with patch('small_reward.small_xp_library',return_value=data):
            self.assertIsNone(recognise_small_xp_mask(mask,235))

    def test_disagreeing_thresholds_abstain(self):
        _,row=next(rows())
        with patch('small_reward.recognise_small_xp_mask',side_effect=[(292,11),(202,11)]),patch('small_reward.recognise_mask',return_value=None):
            self.assertIsNone(recognise(row,'xp'))

    def test_rejection_diagnostics_identify_actual_failure_without_reward(self):
        _,row=next(rows());mask=colour_mask(row,'xp',235)
        clipped=mask.copy();clipped[0,23]=True
        data={k:set(v) for k,v in small_xp_library(235).items()}
        missing={k:v for k,v in data.items() if not k.startswith('d:')}
        data.setdefault('d:0',set()).update(data['d:9'])
        with patch('experimental_tahoma.active',return_value=True),patch('experimental_tahoma.count') as count:
            self.assertIsNone(recognise_small_xp_mask(clipped,235))
            self.assertIsNone(recognise_small_xp_mask(np.zeros_like(mask),235))
            with patch('small_reward.small_xp_library',return_value=missing):
                self.assertIsNone(recognise_small_xp_mask(mask,235))
            with patch('small_reward.small_xp_library',return_value=data):
                self.assertIsNone(recognise_small_xp_mask(mask,235))
            self.assertEqual([c.args[0] for c in count.call_args_list],[
                'small_xp_mask_edge_pixels','small_xp_mask_glyph_height',
                'small_xp_mask_unknown_digit','small_xp_mask_ambiguous_digit'])
        with patch('experimental_tahoma.active',return_value=False),patch('experimental_tahoma.count') as count:
            self.assertIsNone(recognise_small_xp_mask(clipped,235))
            count.assert_not_called()

