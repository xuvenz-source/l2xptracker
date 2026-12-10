import unittest
import numpy as np
from observed_glyph_pairs import build_pair_index
from observed_corpus_audit import summarize,audit


class ObservedCorpusAuditTests(unittest.TestCase):
    def test_joined_same_spelling_path_is_blocked(self):
        # The full joined mask and two single glyphs spell the same text.
        # Its competing segmentation must veto the joined record.
        shape=np.ones((9,1),bool)
        word=np.concatenate((shape,np.zeros((9,1),bool),shape),axis=1)
        joined=np.packbits(word).tobytes().hex()
        idx=build_pair_index([('l',9,1,'ff80','ff80'),('ll',9,3,joined,joined)],9)
        r=summarize(idx,'adena',9,3,(180,195),expected=('l','ll','x'))
        self.assertEqual(r['pair_count'],2)
        self.assertEqual(r['verified_labels'],['l'])
        self.assertEqual(r['labels_without_verified_pair'],['ll'])
        self.assertEqual(r['missing_expected_labels'],['x'])
        self.assertEqual(r['expected_without_verified_pair'],['ll','x'])
        self.assertIn(dict(category='joined',outcome='ambiguous_segmentation',count=1),r['counts'])

    def test_fingerprint_is_order_independent_and_conflict_sensitive(self):
        records=[('l',9,1,'ff80','ff80'),('.',9,1,'0180','0180')]
        def result(rows):return summarize(build_pair_index(rows,9),'adena',9,3,(180,195))
        a=result(records);b=result(reversed(records))
        self.assertEqual(a,b)
        self.assertNotEqual(a['semantic_sha256'],result(records+[('I',9,1,'ff80','ff80')])['semantic_sha256'])
        self.assertIn(dict(category='punctuation',outcome='verified',count=1),a['counts'])

    def test_all_staged_modes_account_for_every_pair(self):
        r=audit()
        self.assertEqual(len(r['profiles']),31)
        for p in r['profiles']:
            self.assertEqual(sum(c['count'] for c in p['counts']),p['pair_count'])
            self.assertTrue(p['pair_count'])
            self.assertFalse(any(c['outcome']=='wrong' for c in p['counts']))
        xp=next(p for p in r['profiles'] if p['profile']=='xp_numeric' and p['mode']=='followup')
        self.assertIn(',',xp['observed_labels'])
        self.assertTrue(any(c['category']=='punctuation' for c in xp['counts']))
