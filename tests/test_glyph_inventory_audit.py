"""Offline glyph corpus auditing and reusable exact-character regression."""
import unittest
from unittest.mock import patch
import numpy as np
from chat_glyphs import inventory_summary,inventory,decode_word


class GlyphInventoryAuditTests(unittest.TestCase):
    def test_real_inventory_summary(self):
        report=inventory_summary()
        self.assertEqual(report['missing'],[])
        self.assertGreaterEqual(report['single_labels'],83)
        self.assertEqual(report['conflicting_shapes'],0)
        self.assertEqual(set(report['profiles']),set(inventory()))
        for profile,thresholds in inventory().items():
            actual=report['profiles'][profile]
            self.assertEqual(set(actual['thresholds']),set(thresholds))
            for t,labels in thresholds.items():
                count=len({(h,w,bits) for variants in labels.values() for h,w,bits in variants})
                self.assertEqual(actual['thresholds'][t]['distinct_shapes'],count)

    def test_counts_are_deduplicated_and_conflicts_visible(self):
        fake={'adena':{'180':{'A':[[9,1,'ff80'],[9,1,'ff80']]},
                        '195':{'A':[[9,1,'ff80']],'B':[[9,1,'ff80']],
                               'AB':[[9,3,'ffffff80']]}}}
        with patch('chat_glyphs.inventory',return_value=fake):
            report=inventory_summary()
        self.assertEqual(report['distinct_shapes'],2)
        self.assertEqual(report['single_labels'],2)
        self.assertEqual(report['joined_labels'],1)
        self.assertEqual(report['conflicting_shapes'],1)
        self.assertEqual(report['profiles']['adena']['common_single_labels'],1)
        self.assertIn('B',report['profiles']['adena']['missing_common'])

    def test_recombined_exact_glyphs_are_not_a_word_dictionary(self):
        data=inventory()
        # Choose only shapes with a unique exact single-character reading,
        # and assemble unfamiliar strings with valid 3-column glyph gaps.
        chosen={}
        for thresholds in data.values():
            for labels in thresholds.values():
                for label,variants in labels.items():
                    if label not in 'WZQABCD0123456789' or len(label)!=1 or label in chosen:continue
                    for h,w,bits in variants:
                        if h!=9:continue
                        mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool)
                        if decode_word(mask)==label:
                            chosen[label]=mask
                            break
        self.assertTrue(set('WZAB0123456789')<=set(chosen))
        for word in ('WZAB','BAZW','90713','24685'):
            chunks=[]
            for label in word:
                if chunks:chunks.append(np.zeros((9,3),bool))
                chunks.append(chosen[label])
            mask=np.concatenate(chunks,axis=1)
            self.assertEqual(decode_word(mask),word)
            self.assertIsNone(decode_word(np.pad(mask,((0,0),(1,0)))))

    def test_geometry_coverage_excludes_width_nesting_and_label_conflicts(self):
        from paired_glyphs import compatible_geometry
        def packed(rows):
            m=np.zeros((9,len(rows[0])),bool)
            for y,row in enumerate(rows):m[y]=[c=='1' for c in row]
            return np.packbits(m).tobytes()
        lo={2:{packed(['11','01']):{'A'},packed(['11','10']):{'B'},
               packed(['11','11']):{'D','E'},packed(['11','00']):{'ot'}},
            1:{packed(['1']):{'C'}}}
        hi={2:{packed(['11']):{'A'},packed(['01','11']):{'B'},
               packed(['10','01']):{'D'},packed(['00','11']):{'ot'},packed(['11','10']):{'C'}}}
        # Use a separately nested joined group with a unique pair.
        hi[2][packed(['11','01'])]={'ot'}
        lo[2][packed(['11','11','11'])]={'ot'}
        report=compatible_geometry(lo,hi,9)
        self.assertEqual(report['common_unique_single_labels'],3)
        self.assertEqual(report['single_labels'],['A'])
        self.assertEqual(report['incompatible_common_single_labels'],['B','C'])
        self.assertEqual(report['compatible_joined_labels'],['ot'])

    def test_real_geometry_coverage_is_bounded_and_has_all_yellow_digits(self):
        from paired_glyphs import geometry_coverage_summary
        report=geometry_coverage_summary()
        self.assertEqual(set(report['profiles']),{'item','adena','consumable','xp'})
        for profile,heights in report['profiles'].items():
            for h,result in heights.items():
                self.assertLessEqual(result['compatible_single_labels'],result['common_unique_single_labels'])
                self.assertEqual(len(result['single_labels']),result['compatible_single_labels'])
                self.assertFalse(set(result['single_labels']) & set(result['incompatible_common_single_labels']))
                self.assertEqual(len(result['incompatible_common_single_labels'])+result['compatible_single_labels'],result['common_unique_single_labels'])
        self.assertTrue(set('0123456789')<=set(report['profiles']['adena']['9']['single_labels']))
