"""Bounded cache parity and strict isolation of immutable observed indexes."""
import unittest
from unittest.mock import patch
import numpy as np
from observed_glyph_pairs import build_pair_index,observed_index
from observed_word_cache import read,clear_cache,cache_summary
from paired_glyphs import decode_observed_masks,THRESHOLDS
from target_pairs_06357 import index as target_index,analyze
from observed_numeric_pairs import numeric_index,FIELDS,decode_field
from target_name_geometry import layout_from_masks
from glyph_core import unpack_mask
from test_06357_target_vital_pairs import target


class ObservedWordCacheTests(unittest.TestCase):
    def setUp(self):
        clear_cache();self.addCleanup(clear_cache)

    def test_exact_repeats_and_index_replacement(self):
        m=np.ones((9,1),bool)
        a=build_pair_index([('l',9,1,'ff80','ff80')],9)
        b=build_pair_index([('I',9,1,'ff80','ff80')],9)
        with patch('observed_word_cache.decode_observed_masks',wraps=decode_observed_masks) as search:
            self.assertEqual(read(m,m,'adena',3,a),('l','verified'))
            self.assertEqual(read(m.copy(),m.copy(),'adena',3,a),('l','verified'))
            self.assertEqual(search.call_count,1)
            self.assertEqual(read(m,m,'adena',3,b),('I','verified'))
            self.assertEqual(search.call_count,2)
            bad=m.copy();bad[3,0]=False
            self.assertIsNone(read(m,bad,'adena',3,a)[0])
            self.assertIsNone(read(m,bad,'adena',3,a)[0])
            self.assertEqual(search.call_count,3)
        self.assertEqual(cache_summary(),dict(entries=3,capacity=512,hits=2,misses=3))

    def test_mutable_overlay_never_cached(self):
        m=np.ones((9,1),bool);key=np.packbits(m).tobytes()
        a={1:{key:{'l'}}};p={1:{(key,key):{'l'}}}
        self.assertEqual(read(m,m,'adena',3,(a,a,p)),('l','verified'))
        a[1][key].add('I')
        self.assertEqual(read(m,m,'adena',3,(a,a,p)),(None,'ambiguous_segmentation'))
        self.assertEqual(cache_summary()['entries'],0)

    def test_gap_threshold_and_weak_edge_isolation(self):
        m=np.ones((8,1),bool);key=np.packbits(m).tobytes()
        idx=build_pair_index([('l',8,1,key.hex(),key.hex())],8)
        word=np.concatenate((m,np.zeros((8,3),bool),m),axis=1)
        self.assertEqual(read(word,word,'target',3,idx,thresholds=(160,190)),('ll','verified'))
        self.assertIsNone(read(word,word,'target',2,idx,thresholds=(160,190),weak_edges=True)[0])
        self.assertEqual(read(word,word,'target',3,idx,thresholds=(160,190),weak_edges=True),('ll','verified'))
        self.assertEqual(read(word,word,'target',3,idx,thresholds=(161,191),weak_edges=True),(None,'unsupported_weak_edges'))
        self.assertEqual(cache_summary()['entries'],4)

    def test_capacity_and_clear(self):
        m=np.ones((9,1),bool)
        for i in range(520):
            idx=build_pair_index([('l',9,1,'ff80','ff80')],9)
            self.assertEqual(read(m,m,'adena',3,idx),('l','verified'))
        self.assertEqual(cache_summary()['entries'],512)
        clear_cache();self.assertEqual(cache_summary()['entries'],0)

    def test_joined_and_punctuation_corpus_cache_parity(self):
        cases=[]
        for p in ('adena','consumable'):
            for h in (9,12):
                cases.append((p,h,3,THRESHOLDS[p],False,observed_index(p,h,True)))
        cases.append(('target',8,2,(160,190),True,target_index(True,True,True)))
        for field,(p,h) in FIELDS.items():
            cases.append((p,h,4,THRESHOLDS[p],False,numeric_index(field,True,True,True,True)))
        joined=punctuation=0
        for p,h,gap,ts,weak,indexes in cases:
            a,b,pairs=indexes
            def lookup(_,t,hh):return a if t==ts[0] else b
            for w,bucket in pairs.items():
                for (lo,hi),labels in bucket.items():
                    if not any(len(label)>1 or not label.isalnum() for label in labels):continue
                    joined+=any(len(label)>1 for label in labels)
                    punctuation+=any(not label.isalnum() for label in labels)
                    low,high=(unpack_mask(bits,h,w) for bits in (lo,hi))
                    expected=decode_observed_masks(low,high,p,gap,lookup,pairs,thresholds=ts,weak_edges=weak)
                    self.assertEqual(read(low,high,p,gap,indexes,thresholds=ts,weak_edges=weak),expected)
                    self.assertEqual(read(low,high,p,gap,indexes,thresholds=ts,weak_edges=weak),expected)
        self.assertGreater(joined,0);self.assertGreater(punctuation,0)
        self.assertGreater(cache_summary()['hits'],0)

    def test_target_replay_mode_and_mutable_result_isolation(self):
        pair=target(560)
        self.assertIsNone(analyze(pair,'geometry_verified')['candidate'])
        r=analyze(pair,'geometry_verified',expanded=True)
        self.assertEqual(r['candidate'],'Kadif Werewolf')
        r['words'][0]['candidate']='wrong'
        self.assertEqual(analyze(pair,'geometry_verified',expanded=True)['candidate'],'Kadif Werewolf')
        self.assertIsNone(analyze(pair,'geometry_verified')['candidate'])

    def test_target_layout_invalid_inputs_fail_closed(self):
        m=np.zeros((18,125),bool)
        self.assertEqual(layout_from_masks((m,m),'geometry_verified'),(None,'threshold_bounds'))
        self.assertEqual(layout_from_masks((m,m[:1]),'geometry_verified'),(None,'geometry'))
        hi=m.copy();hi[5,5]=True
        self.assertEqual(layout_from_masks((m,hi),'geometry_verified'),(None,'non_nested'))
        hi[0,0]=True
        self.assertEqual(layout_from_masks((hi,hi),'geometry_verified'),(None,'edge_pixels'))
