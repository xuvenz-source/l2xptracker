import json,unittest
from unittest.mock import patch
import numpy as np
from numeric_glyph_coverage import NumericGlyphCoverage
from glyph_review_queue import ReviewQueue
from reward_digit_audit import inspect_observed_fields
from test_06357_final_evidence import fixture


class NumericGlyphCoverageTests(unittest.TestCase):
    def test_field_isolation_and_repeated_samples(self):
        m=np.ones((9,2),bool);m[1,0]=False
        c=NumericGlyphCoverage()
        with patch('numeric_glyph_coverage.numeric_index',return_value=({},{},{})):
            for f in ('sp','adena','adena'):
                c.inspect(m,m,f,sample_id='row-01',result=(None,'no_common_segmentation'))
        fields=c.summary()['fields']
        a=fields['adena']['review_queue']['entries'][0]
        b=fields['sp']['review_queue']['entries'][0]
        self.assertNotEqual(a['id'],b['id'])
        self.assertEqual((a['occurrences'],a['samples'],a['distinct_failed_word_shapes']),(2,2,1))
        self.assertEqual(b['occurrences'],1)
        self.assertEqual(fields['xp']['samples'],0)
        self.assertEqual(a['status'],'missing_both')
        self.assertNotIn('low_hex',json.dumps(fields))

    def test_grammar_and_verified_fields_do_not_enter_queue(self):
        m=np.ones((9,1),bool);c=NumericGlyphCoverage()
        with patch('numeric_glyph_coverage.numeric_index',side_effect=AssertionError('no search')):
            c.inspect(m,m,'adena',result=(None,'numeric_grammar'))
            c.inspect(m,m,'adena',result=(12,'verified'))
        r=c.summary()['fields']['adena']
        self.assertEqual(r['reasons'],{'numeric_grammar':1,'verified':1})
        self.assertEqual(r['review_queue']['total'],0)

    def test_actual_retained_numeric_field_unchanged(self):
        _,pair=fixture(26)
        baseline=inspect_observed_fields(pair,'adena',followup=True)
        c=NumericGlyphCoverage()
        with patch('numeric_glyph_coverage.decode_field',side_effect=AssertionError('reuse result')):
            current=inspect_observed_fields(pair,'adena',followup=True,coverage=c,sample_id='row-26')
        self.assertEqual(current,baseline)
        r=c.summary()['fields']['adena']
        self.assertEqual(r['samples'],1)
        reason=baseline['fields'][0]['followup_06357']['reason']
        self.assertEqual(r['reasons'],{reason:1})

    def test_queue_report_is_detached(self):
        q=ReviewQueue(b'test:')
        key=(9,1,b'a',b'b')
        q.record(key,'missing_both','word',1,dict(start=0))
        report=q.report();report['entries'][0]['first_example']['start']=99
        self.assertEqual(q.report()['entries'][0]['first_example']['start'],0)
