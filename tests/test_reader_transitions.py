"""Fixed reader outcome matrices must separate abstention from unavailable."""
import unittest
from reviewed_native_audit import reviewed_xp_summary,reviewed_colour_summary,reviewed_shape_summary,OUTCOMES

class ReaderTransitionTests(unittest.TestCase):
    def test_every_outcome_pair_is_retained_and_ordered(self):
        rows=[]
        for a in OUTCOMES:
            for b in OUTCOMES:
                rows.append(dict(kind='xp',status='compared',comparison={
                    'context_alternate':a,'reviewed_xp_context':b}))
        result=reviewed_xp_summary(rows)[0]
        self.assertEqual(result['rows'],16)
        self.assertEqual(result['comparable'],9)
        self.assertEqual(result['counts'],[dict(baseline=a,alternate=b,count=1) for a in OUTCOMES for b in OUTCOMES])

    def test_missing_and_failed_readers_never_become_abstentions(self):
        rows=[dict(kind='xp',status='unavailable',comparison={'context_alternate':'correct','reviewed_xp_context':'correct'}),
              dict(kind='xp',status='compared',comparison={'context_alternate':'abstained'}),
              dict(kind='xp',status='compared',comparison={'context_alternate':'invalid','reviewed_xp_context':'correct'}),
              dict(kind='item',status='compared',comparison={'context_alternate':'correct'})]
        result=reviewed_xp_summary(rows)[0]
        self.assertEqual(result['rows'],3)
        self.assertEqual(result['comparable'],0)
        self.assertEqual(result['counts'],[
            dict(baseline='abstained',alternate='unavailable',count=1),
            dict(baseline='unavailable',alternate='correct',count=1),
            dict(baseline='unavailable',alternate='unavailable',count=1)])

    def test_previous_fixed_overlay_pairs_and_empty_cohorts(self):
        rows=[dict(kind='item',status='compared',comparison={'context_alternate':'abstained','reviewed_green_name':'correct','yellow_context_alternate':'correct','reviewed_yellow_name':'wrong'}),
              dict(kind='adena',status='compared',comparison={'paired':'abstained','reviewed_digit':'correct'})]
        self.assertEqual(reviewed_xp_summary(rows),[])
        colour=reviewed_colour_summary(rows)
        self.assertEqual(len(colour),1)
        self.assertEqual(colour[0]['counts'],[dict(baseline='abstained',alternate='correct',count=1)])
        shape=reviewed_shape_summary(rows)
        self.assertEqual([r['kind'] for r in shape],['adena','item'])
        self.assertEqual(shape[1]['counts'],[dict(baseline='correct',alternate='wrong',count=1)])
