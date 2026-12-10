"""Packed coverage and research index optimizations preserve exact semantics."""
import unittest
from unittest.mock import patch
import numpy as np
import paired_glyphs as paired
from immutable_glyph_index import frozen_index,mutable_index_copy
from glyph_index_audit import audit,index_summary
from joined_glyph_1106_replay import overlay


def reference(packed,h,w):
    mask=np.unpackbits(np.frombuffer(packed,np.uint8),count=h*w).reshape(h,w)
    return bool(mask[:,0].any() and mask[:,-1].any()),int.from_bytes(packed,'big')


class PackedGeometryAuditTests(unittest.TestCase):
    def test_packed_edge_parity_for_every_width_and_baseline(self):
        rng=np.random.default_rng(6358)
        for h in (9,12):
            for w in range(1,129):
                mask=rng.random((h,w))<.2
                for body in (mask,np.zeros_like(mask),np.ones_like(mask),mask[:,::-1]):
                    raw=np.packbits(body).tobytes()
                    for value in (raw,raw+b'\xff',raw[:-1]):
                        self.assertEqual(paired.packed_edge_columns(value,h,w),reference(value,h,w))
        self.assertLessEqual(paired._outer_column_bits.cache_info().currsize,256)

    def test_static_corpus_geometry_report_identical(self):
        actual=paired.geometry_coverage_summary()
        with patch('paired_glyphs.packed_edge_columns',side_effect=reference):
            self.assertEqual(paired.geometry_coverage_summary(),actual)

    def test_semantic_fingerprint_independent_of_order_and_container_type(self):
        base={1:{b'a':{'I','l'},b'b':{'2'}},2:{b'c':{'ab'}}}
        reordered={2:{b'c':{'ab'}},1:{b'b':{'2'},b'a':{'l','I'}}}
        report=index_summary(base)
        self.assertEqual(report,index_summary(frozen_index({},reordered,preserve_existing=False)))
        self.assertEqual(report['shapes'],3);self.assertEqual(report['conflicting_shapes'],1)
        copy=mutable_index_copy(base);copy[1][b'a'].add('1')
        self.assertNotEqual(report['semantic_sha256'],index_summary(copy)['semantic_sha256'])
        self.assertEqual(index_summary(base),report)
        changed={1:{b'a':{'Il'},b'b':{'2'}},2:{b'c':{'ab'}}}
        self.assertNotEqual(report['semantic_sha256'],index_summary(changed)['semantic_sha256'])

    def test_full_audit_is_repeatable_and_covers_all_profiles(self):
        a=audit();b=audit()
        self.assertEqual(a,b)
        self.assertEqual(len(a['indexes']),34)
        self.assertEqual(a['totals']['shapes'],sum(r['shapes'] for r in a['indexes']))
        self.assertEqual({r['index'] for r in a['indexes']},{'pooled','paired','item','item_descender'})
        self.assertTrue(all(len(r['semantic_sha256'])==64 for r in a['indexes']))

    def test_joined_overlay_copies_once_per_changed_index(self):
        records=[(source,180,label,9,2,bits) for source in (1,2)
                 for label,bits in (('W',b'a'),('ow',b'b'))]
        original=frozen_index({}, {1:{b'c':{'i'}}},preserve_existing=False)
        with patch('joined_glyph_1106_replay.mutable_index_copy',wraps=mutable_index_copy) as clone:
            indexes,report=overlay(records,lambda *args:original)
            clone.assert_called_once_with(original)
        self.assertEqual(len(report),2)
        self.assertEqual(indexes[('adena',180,9)][2],{b'a':{'W'},b'b':{'ow'}})
        self.assertNotIn(2,original)

if __name__=='__main__':unittest.main()
