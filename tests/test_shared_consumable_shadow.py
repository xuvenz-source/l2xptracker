"""Blue native glyph comparison: preserve authorization and test exact grammar."""
import unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from shared_consumable import candidate_details,canonical_candidate,recognise_d_grade
from tracker import configured_ocr_rows
from test_arrow_shot_06319 import SHOTS,row_from_masks
from test_small_reward_reliability import rows as historical_rows
from performance_stats import PerformanceStats


class SharedConsumableShadowTests(unittest.TestCase):
    def test_real_blue_d_grade_rows(self):
        for pair in SHOTS:
            row=row_from_masks(pair,True)
            details=candidate_details(row)
            self.assertIsNotNone(details)
            self.assertEqual(details[:2],('Use Soulshot: D-Grade.','Use Soulshot: D Grade.'))
            self.assertEqual(details[3],9)
            self.assertEqual(recognise_d_grade(row),details[1])
            self.assertIsNone(candidate_details(row[:,30:]))
            damaged=row.copy();damaged[0,100]=(0,170,255)
            self.assertIsNone(candidate_details(damaged))
            wrong=row.copy();wrong[:,:,0]=wrong[:,:,2]
            self.assertIsNone(candidate_details(wrong))
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('native D grade')),patch('experimental_tahoma.count') as count:
                out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(out,[('template_line',details[1])])
            count.assert_any_call('shared_shot_shadow_native_agree')

    def test_other_grade_and_generic_grammar(self):
        for shot in ('Soulshot','Spiritshot','Blessed Spiritshot'):
            for grade in 'DCSBA':
                self.assertEqual(canonical_candidate(f'Use {shot}: {grade}-Grade.'),f'Use {shot}: {grade} Grade.')
        self.assertEqual(canonical_candidate('Use Soulshot: No Grade.'),'Use Soulshot: No Grade.')
        self.assertEqual(canonical_candidate('Use Healing Potion.'),'Use Healing Potion.')
        for invalid in ('Use Soulshot: O-Grade.','Use Soulshot: X Grade.',
                        'Use 3 Healing Potion.','Use Healing Potion x2.',
                        'Use Soulshot.','Use Healing Potion','You have earned Healing Potion.',
                        'Use Soulshot: D--Grade.','Use Soulshot: 0-Grade.'):
            self.assertIsNone(canonical_candidate(invalid))

    def test_historical_no_grade_does_not_change_authorization(self):
        for _,value,row in historical_rows():
            if value!='shot':continue
            details=candidate_details(row)
            if details is not None:
                self.assertEqual(details[1],'Use Soulshot: No Grade.')
            self.assertIsNone(recognise_d_grade(row))

    def test_other_candidates_are_shadow_only(self):
        row=row_from_masks(SHOTS[0],True)
        stats=PerformanceStats()
        for candidate,ocr_text,expected in (
            ('Use Soulshot: C Grade.','Use Soulshot: C Grade.','ocr_agree'),
            ('Use Healing Potion.','Use Mana Potion.','disagree'),
        ):
            with patch('tracker.performance',stats),patch('tracker.tahoma_active',return_value=True),patch('shared_consumable.candidate_details',return_value=(candidate,candidate,True,9)),patch('tracker.recognise_native_chat',return_value=None),patch('tracker.single_ocr',return_value=ocr_text) as ocr,patch('experimental_tahoma.count') as count:
                out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(out,[('line',ocr_text)])
            self.assertEqual(ocr.call_count,2)
            count.assert_any_call('shared_shot_shadow_'+expected)
        self.assertEqual(stats.report()['operations']['recognition_shared_consumable']['calls'],2)

    def test_optional_strict_failure_preserves_verified_d_grade(self):
        row=row_from_masks(SHOTS[0],True)
        with patch('paired_glyphs.paired_word',side_effect=RuntimeError('diagnostic failure')):
            self.assertEqual(recognise_d_grade(row),'Use Soulshot: D Grade.')

    def test_final_06328_d_grade_review_exact_pair(self):
        import base64,zlib
        from shared_consumable import _blue_layout,_verified_d_grade_pair
        # Cropped nine-row foreground masks only; no raw screenshot or chat history.
        encoded=(
            'eJxrYWCwYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAS3twlMYOFgVPJQYmnhUHBQUHDo8FBi7AhUEVR0YBFQniCkwqI8n0FEY+KJCQuYuCd4eAo/EtBg4BLxEPEIYGTgUHHpZGQQYGAQUuFS8HBoYRJScmksKHhgYXDJUuCwQgXDR14pmQYAj9semw==',
            'eJxrYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwMAQ3twlMYOFgUPJQYmjhUHBQUHDo8FBg7AhUEVR0YBFQniCkwqI8n4FFY+KJCQuYuCd4eAo/EtBg4BLxEPEIYGTgUHHpZGQAmsOkwqXA4dDCJKTkwmiQcMDC4JKhwGGFCoZCXimJBgAoFRwU',
        )
        row=np.zeros((16,345,3),np.uint8)
        for value,threshold in zip(encoded,(230,250)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(value)),np.uint8),count=9*129).reshape(9,129).astype(bool)
            row[4:13,24:153][mask]=(0,170,threshold)
        self.assertTrue(_verified_d_grade_pair(*_blue_layout(row)))
        self.assertEqual(recognise_d_grade(row),'Use Soulshot: D Grade.')
        with patch('shared_consumable.decode_word',return_value=None):
            self.assertEqual(recognise_d_grade(row),'Use Soulshot: D Grade.')
            # An altered grade, a one-threshold change, or edge clipping
            # must not pass the exact evidence fallback.
            damaged=row.copy();damaged[:,105:112]=0
            self.assertIsNone(recognise_d_grade(damaged))
            different=row.copy()
            y,x=np.argwhere(different[:,:,2]==250)[0]
            different[y,x,2]=230
            self.assertIsNone(recognise_d_grade(different))
            self.assertIsNone(recognise_d_grade(row[:,30:]))
            edge=row.copy();edge[0,100]=(0,170,255)
            self.assertIsNone(recognise_d_grade(edge))
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified native D grade')):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line','Use Soulshot: D Grade.')])
