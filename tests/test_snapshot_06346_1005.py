import unittest
from unittest.mock import patch
import numpy as np
import small_reward as small
from chat_native import colour_mask,parts,signature
from snapshot_06346_1005_data import xp_cases
from snapshot_06346_1005_replay import run_replay
from evidence_release_gate import verify_loot_report
import xp_exact17 as exact


class Snapshot1005Tests(unittest.TestCase):
    def test_existing_nine_and_new_seven_are_exact_and_separate(self):
        prior={t:small.merge_small_library('xp',t,small.XP_SMALL_GLYPHS) for t in (235,245)}
        seven=('9x6',int('fc108210420040',16))
        nine_low=('9x6',int('30286185d00260',16))
        nine_high=('9x6',int('30286184d00260',16))
        self.assertEqual({label for label,values in prior[235].items() if seven in values},{'d:7'})
        self.assertEqual({label for label,values in prior[245].items() if seven in values},set())
        self.assertEqual({label for label,values in small.small_xp_library(245).items() if seven in values},{'d:7'})
        self.assertIn(nine_low,prior[235]['d:9']);self.assertIn(nine_high,prior[245]['d:9'])
        for n,row in xp_cases():
            if n not in (8,16):continue
            for t,sp in ((235,nine_low),(245,nine_high)):
                mask=colour_mask(row,'xp',t);words=parts(mask,5)
                a,b=words[3];word=mask[:,a:b];l,r=parts(word,1)[-1]
                self.assertEqual(signature(word[:,l:r]),seven)
                a,b=words[6];self.assertEqual(signature(mask[:,a:b]),sp)

    def test_new_variant_never_overrides_competing_digit_or_word(self):
        sig=('9x6',int('fc108210420040',16))
        try:
            for label in ('d:8','w:SP.'):
                small.small_xp_library.cache_clear()
                with patch('small_reward.merge_small_library',return_value={label:{sig}}):
                    self.assertNotIn(sig,small.small_xp_library(245).get('d:7',set()))
        finally:
            small.small_xp_library.cache_clear()
            exact.digits.cache_clear();exact.word_labels.cache_clear()

    def test_recovered_clean_partial_and_existing_controls(self):
        report=run_replay()
        rows={r['row']:r for r in report['xp']}
        self.assertEqual(set(rows),{8,16,18,21,23,25})
        self.assertIsNone(rows[16]['baseline'])
        self.assertEqual(rows[16]['updated'],(237,9))
        for n in (18,21,23,25):
            self.assertEqual(rows[n]['baseline'],(237,9))
            self.assertEqual(rows[n]['updated'],(237,9))
        self.assertIn(rows[8]['updated'],(None,(237,9)))
        self.assertEqual(report['loot_source_rows'],7)
        verify_loot_report(report['loot'],6)
        self.assertEqual(run_replay(),report)

    def test_native_negative_controls_still_abstain(self):
        row=dict(xp_cases())[16]
        for altered in (np.zeros_like(row),row[:,23:],row[:,:,::-1].copy()):
            # Magenta is symmetric under RGB reversal; use explicit wrong hue instead.
            if np.array_equal(altered,row):continue
            self.assertIsNone(small.recognise(altered,'xp'))
            self.assertIsNone(exact.recognise_padded(altered))
        wrong=row.copy();wrong[:,:,1]=wrong[:,:,0];wrong[:,:,2]=0
        self.assertIsNone(small.recognise(wrong,'xp'))
        self.assertIsNone(exact.recognise_padded(wrong))

    def test_experimental_pipeline_recovers_clean_partial_without_ocr(self):
        from tracker import configured_ocr_rows,parse
        from chat_style import CUSTOM_COLOURS
        row=dict(xp_cases())[16]
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('Exact native reward should bypass OCR')) as ocr:
            outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(len(outcomes),1)
        self.assertEqual(outcomes[0][0],'template_line')
        self.assertEqual(parse(outcomes[0][1]),parse('You have acquired 237 XP and 9 SP.'))
        ocr.assert_not_called()

    def test_variant_isolated_to_upper_threshold_small_xp(self):
        sig=('9x6',int('fc108210420040',16))
        # Both observed threshold shapes of the 7 are identical; no
        # change to the Adena inventory or existing lower-threshold data.
        # The later 11:06 bundle separately verified one lower-threshold 6.
        baseline=small.merge_small_library('xp',235,small.XP_SMALL_GLYPHS)
        baseline.setdefault('d:6',set()).update(('9x6',int(bits,16)) for bits in ('19002c82185030','19002c82184030'))
        # The 13:28 bundle independently verifies this lower-threshold 9.
        baseline.setdefault('d:9',set()).add(('9x6',int('32286185d00260',16)))
        # Final 14:41 evidence: one cross-bundle SP variant and five
        # already-known historical context masks consolidated into Small.
        for label,encoded in (
            ('w:SP.','9x14:79c20408112044312017005000417104'),
            ('w:have','9x25:8000004000002c3908d102401881248c44907e24442112230088d00380'),
            ('w:acquired','12x46:000000100004000000000017063c8928c3c2011224809109044892224524112248f9189044892204624112248011686346920e340001000000000004000000000010000000'),
            ('w:acquired','12x46:000000100004000000000017063c8928c3c2011224808109044892224524112248f9189044892204624112248011686346920e340001000000000004000000000010000000'),
            ('w:XP','9x12:81c89051171121271c5108900100'),
            ('w:and','9x19:0000200005c5878489109122922462448c48916911a0'),
        ):
            shape,bits=encoded.split(':');variant=(shape,int(bits,16))
            historical={key for data in (exact.verified(235),exact.historical()[235])
                        for key,values in data.items() if variant in values}
            competing={key for key,values in baseline.items() if variant in values}|historical
            # The new SP word is supported by separate cross-bundle evidence;
            # other additions must already be uniquely verified historically.
            if competing<={label} and (label=='w:SP.' or historical=={label}):
                baseline.setdefault(label,set()).add(variant)
            else:
                self.assertNotIn(variant,small.small_xp_library(235).get(label,set())-baseline.get(label,set()))
        self.assertEqual(small.small_xp_library(235),baseline)
        self.assertEqual({label for label,values in small.small_xp_library(235).items() if sig in values},{'d:7'})
        self.assertEqual(exact.digits(245)[sig],{'7'})
        self.assertEqual(exact.word_labels(245)[sig],{'d:7'})

    def test_earlier_partial_samples_have_same_exact_seven_without_wrong_reward(self):
        from snapshot_06346_1005_data import earlier_xp_cases
        sig=('9x6',int('fc108210420040',16))
        rows=list(earlier_xp_cases())
        self.assertEqual([n for n,_ in rows],['0833/02','0913/07','0913/08'])
        for n,row in rows:
            with self.subTest(source=n):
                for threshold in (235,245):
                    mask=colour_mask(row,'xp',threshold)
                    a,b=parts(mask,5)[3];word=mask[:,a:b];l,r=parts(word,1)[-1]
                    self.assertEqual(signature(word[:,l:r]),sig)
                actual=small.recognise(row,'xp') or exact.recognise(row) or exact.recognise_padded(row) or exact.recognise_descender_edge(row)
                self.assertIn(actual,(None,(237,9)))
