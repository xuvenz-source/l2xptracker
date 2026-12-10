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
