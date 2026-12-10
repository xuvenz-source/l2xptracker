"""Cross-export queue merging before truncation, with real target evidence."""
import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from glyph_review_queue import ReviewQueue
from consolidate_glyph_evidence import collect
from target_evidence import TargetEvidence


class ConsolidatedGlyphTests(unittest.TestCase):
    def test_merge_recovers_shapes_below_local_cutoff(self):
        a,b=ReviewQueue(b'test:'),ReviewQueue(b'test:')
        shared=(8,1,b'x',b'y')
        for q,prefix in ((a,'a'),(b,'b')):
            for i in range(55):
                key=(8,1,bytes([i]),prefix.encode())
                q.record(key,'missing_low',prefix+str(i),1,dict(sample_id=i))
                q.record(key,'missing_low',prefix+str(i),2,dict(sample_id=i))
            q.record(shared,'missing_high','same-word',3,dict(sample_id=100))
            self.assertNotIn(q.shape_id(*shared),[e['id'] for e in q.report()['entries']])
        merged=ReviewQueue(b'test:')
        merged.merge_source(a,'a');merged.merge_source(b,'b')
        self.assertEqual(merged.report()['total'],111)
        e=next(e for e in merged.report()['entries'] if e['id']==merged.shape_id(*shared))
        self.assertEqual((e['distinct_source_archives'],e['distinct_failed_word_shapes'],e['samples']),(2,1,2))
        self.assertEqual(e['first_example']['source'],'a')
        self.assertEqual(merged.report()['entries'][0],e)
        with self.assertRaises(ValueError):merged.merge_source(a,'a')

    def test_merge_deduplicates_words_and_rejects_conflicting_classification(self):
        key=(8,1,b'a',b'b')
        a,b=ReviewQueue(b'test:'),ReviewQueue(b'test:')
        a.record(key,'missing_low','one',1,dict(sample_id=1))
        b.record(key,'missing_low','one',1,dict(sample_id=1))
        b.record(key,'missing_low','two',1,dict(sample_id=1))
        merged=ReviewQueue(b'test:')
        merged.merge_source(a,'a');merged.merge_source(b,'b')
        e=merged.report()['entries'][0]
        self.assertEqual((e['distinct_failed_word_shapes'],e['occurrences'],e['samples']),(2,3,2))
        c=ReviewQueue(b'test:');c.record(key,'missing_high','one',1,{})
        with self.assertRaises(ValueError):merged.merge_source(c,'c')
        with self.assertRaises(ValueError):merged.merge_source(ReviewQueue(b'other:'),'c')
        self.assertEqual(merged.report()['entries'][0],e)

    def test_real_target_exports_deduplicate_byte_identical_sources(self):
        # An isolated 8px shape with valid geometry but no known index.
        frame=np.zeros((18,125,3),np.uint8);frame[4:12,58:63]=190
        region=dict(left=0,top=0,width=125,height=18)
        with tempfile.TemporaryDirectory() as root:
            a,b,c=(Path(root)/x for x in ('a.zip','b.zip','copy.zip'))
            for i,path in enumerate((a,b)):
                ev=TargetEvidence()
                self.assertTrue(ev.record(f'2026-12-08T07:00:0{i}+00:00',frame,region))
                ev.export(path)
            c.write_bytes(a.read_bytes())
            with patch('target_glyph_coverage.profile_indexes',return_value=({},{},{})):
                result=collect([('target',p,None) for p in (a,b,c)])
                reverse=collect([('target',p,None) for p in (c,b,a)])
            self.assertEqual(result,reverse)
            self.assertEqual(result['duplicate_sources_skipped'],1)
            self.assertEqual(len(result['sources']),2)
            queue=result['profiles']['target']
            self.assertEqual(queue['total'],1)
            e=queue['entries'][0]
            self.assertEqual((e['distinct_source_archives'],e['distinct_failed_word_shapes'],e['samples']),(2,1,2))
            self.assertNotIn(str(a),str(result))

    def test_bad_selection_and_digest_are_rejected(self):
        with self.assertRaises(ValueError):collect([])
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'raw.zip';p.write_bytes(b'not an archive')
            with self.assertRaisesRegex(ValueError,'digest mismatch'):
                collect([('chat',p,dict(schema=1,sha256='0'*64,rows={
                    'row-01':dict(profile='item',text='Test.',cohort='control')}))])
