"""Exact-run failure categories and reviewed target evidence audit."""
import json,unittest
from unittest.mock import patch
import numpy as np
from target_glyph_coverage import GlyphCoverageAudit,run_status
from target_pairs_06357 import name_layout
from target_evidence_audit import audit
from test_06357_target_vital_pairs import target


class TargetGlyphCoverageTests(unittest.TestCase):
    def test_failure_categories(self):
        for one,two,witness,expected in (
            ((),(),(),'missing_both'),
            ((),('a',),(),'missing_low'),
            (('a',),(),(),'missing_high'),
            (('a',),('b',),(),'threshold_conflict'),
            (('a','b'),('a',),('a',),'ambiguous_label'),
            (('a',),('a',),(),'unwitnessed_pair'),
            (('a',),('a',),('b',),'unwitnessed_pair'),
            (('a',),('a',),('a',),'witnessed')):
            with self.subTest(expected=expected):
                self.assertEqual(run_status(b'l',b'h',1,{1:{b'l':one}},
                        {1:{b'h':two}},{1:{(b'l',b'h'):witness}}),expected)

    def test_counts_occurrences_and_exact_unique_shapes_without_labels(self):
        lo=np.ones((8,3),bool);hi=lo.copy();hi[1,1]=False
        # Two contiguous runs separated by one blank column.
        blank=np.zeros((8,1),bool)
        low=np.concatenate((lo,blank,lo),axis=1)
        high=np.concatenate((hi,blank,hi),axis=1)
        l=np.packbits(lo).tobytes();r=np.packbits(hi).tobytes()
        a={3:{l:{'private'}}};b={3:{r:{'private'}}}
        c=GlyphCoverageAudit()
        with patch('target_glyph_coverage.profile_indexes',return_value=(a,b,{})):
            first=c.inspect((low,high,[(0,7)]))
            second=c.inspect((low,high,[(0,7)]))
        self.assertEqual(first[0]['reason'],'no_common_segmentation')
        self.assertEqual(first[0]['runs'],[
            dict(start=0,stop=3,status='unwitnessed_pair',first_seen=True),
            dict(start=4,stop=7,status='unwitnessed_pair',first_seen=False)])
        self.assertFalse(any(r['first_seen'] for r in second[0]['runs']))
        summary=c.summary()
        self.assertEqual(summary['words'],{'8':{'no_common_segmentation':2}})
        self.assertEqual(summary['failed_word_runs'],{'8':{'unwitnessed_pair':4}})
        self.assertEqual(summary['unique_failed_word_runs'],{'8':{'unwitnessed_pair':1}})
        self.assertNotIn('private',json.dumps([first,second,summary]))
        self.assertEqual(a,{3:{l:{'private'}}})

    def test_witnessed_run_does_not_imply_unique_word(self):
        lo=np.ones((8,1),bool);gap=np.zeros((8,1),bool)
        word=np.concatenate((lo,gap,lo),axis=1)
        k=np.packbits(lo).tobytes();joined=np.packbits(word).tobytes()
        a={1:{k:{'l'}},3:{joined:{'ll'}}}
        pairs={1:{(k,k):{'l'}},3:{(joined,joined):{'ll'}}}
        c=GlyphCoverageAudit()
        with patch('target_glyph_coverage.profile_indexes',return_value=(a,a,pairs)):
            result=c.inspect((word,word,[(0,3)]))
        self.assertEqual(result[0]['reason'],'ambiguous_segmentation')
        self.assertEqual([r['status'] for r in result[0]['runs']],['witnessed','witnessed'])

    def test_reviewed_controls_and_opt_in_integration(self):
        frames=[]
        for i in (551,560,562):
            lo,hi=target(i)
            self.assertIsNotNone(name_layout((lo,hi),'geometry_verified')[0])
            gray=np.zeros(lo.shape,np.uint8);gray[lo]=160;gray[hi]=190
            frame=np.repeat(gray[:,:,None],3,axis=2)
            frames.append((dict(id=i,captured=f'2026-12-08T07:00:{len(frames):02d}',
                name=dict(left=0,top=0,width=125,height=18)),frame))
        with patch('target_glyph_coverage.profile_indexes',side_effect=AssertionError('opt-in only')):
            baseline=audit(frames)
        result=audit(frames,glyph_coverage=True)
        self.assertEqual(baseline['geometry'],result['geometry'])
        self.assertNotIn('glyph_coverage',baseline)
        self.assertEqual(result['glyph_coverage']['words'],{'8':{'verified':6}})
        self.assertEqual(result['glyph_coverage']['failed_word_runs'],{})
        self.assertTrue(all(not w['runs'] for d in result['details'] for w in d['glyph_words']))
        self.assertNotIn('Werewolf',json.dumps(result))
        self.assertEqual(audit([],glyph_coverage=True)['glyph_coverage']['words'],{})

    def test_review_queue_prioritizes_distinct_words_over_repetition(self):
        from target_glyph_coverage import shape_id
        # A appears twice in one word and in another word. B appears in
        # one repeatedly captured word only. Neither has a corpus entry.
        a=np.ones((8,1),bool)
        b=np.ones((8,2),bool);b[1,1]=False
        c=np.ones((8,3),bool);c[2,1]=False
        gap=np.zeros((8,1),bool)
        aa=np.concatenate((a,gap,a),axis=1)
        ac=np.concatenate((a,gap,c),axis=1)
        coverage=GlyphCoverageAudit()
        with patch('target_glyph_coverage.profile_indexes',return_value=({},{},{})):
            coverage.inspect((aa,aa,[(0,3)]),sample_id=10)
            coverage.inspect((ac,ac,[(0,5)]),sample_id=11)
            for i in range(12,22):
                coverage.inspect((b,b,[(0,2)]),sample_id=i)
        result=coverage.review_queue()
        self.assertEqual(result['total'],3)
        first=result['entries'][0]
        bits=np.packbits(a).tobytes()
        self.assertEqual(first['id'],shape_id(8,1,bits,bits))
        self.assertEqual((first['distinct_failed_word_shapes'],first['samples'],first['occurrences']),(2,2,3))
        self.assertEqual(first['first_example'],dict(sample_id=10,sample_ordinal=1,
                       word_start=0,word_stop=3,start=0,stop=1))
        self.assertEqual(result['entries'][1]['samples'],10)
        self.assertNotIn('words',first)
        self.assertNotIn('last_sample',first)
        self.assertEqual(coverage.review_queue(),result)
        with patch('target_glyph_coverage.REVIEW_LIMIT',1):
            bounded=coverage.review_queue()
        self.assertEqual((bounded['total'],bounded['omitted'],len(bounded['entries'])),(3,2,1))

    def test_identity_is_dimension_and_threshold_specific(self):
        from target_glyph_coverage import shape_id
        a=b'0123456789';b=b'0123456788'
        self.assertEqual(shape_id(8,10,a,b),shape_id(8,10,a,b))
        self.assertNotEqual(shape_id(8,10,a,b),shape_id(10,8,a,b))
        self.assertNotEqual(shape_id(8,10,a,b),shape_id(8,10,b,a))
        self.assertNotEqual(shape_id(8,10,a,b),shape_id(8,10,a,a))
        self.assertEqual(len(shape_id(8,10,a,b)),64)

    def test_witnessed_runs_never_enter_review_queue(self):
        a=np.ones((8,1),bool)
        gap=np.zeros((8,1),bool)
        word=np.concatenate((a,gap,a),axis=1)
        key=np.packbits(a).tobytes()
        whole=np.packbits(word).tobytes()
        idx={1:{key:{'l'}},3:{whole:{'ll'}}}
        pairs={1:{(key,key):{'l'}},3:{(whole,whole):{'ll'}}}
        coverage=GlyphCoverageAudit()
        with patch('target_glyph_coverage.profile_indexes',return_value=(idx,idx,pairs)):
            report=coverage.inspect((word,word,[(0,3)]),sample_id=8)
        self.assertEqual(report[0]['reason'],'ambiguous_segmentation')
        self.assertEqual(coverage.review_queue()['total'],0)
