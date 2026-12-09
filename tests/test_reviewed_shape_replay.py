import unittest
from reviewed_native_audit import numeric_comparison,item_comparison,reviewed_shape_summary
from test_reviewed_06354_1716_foregrounds import cases

class ReviewedShapeReplayTests(unittest.TestCase):
    def test_fixed_reviewed_shadow_scores_pinned_training_rows(self):
        results=[]
        for i,event,row,_,_ in cases():
            if event[0]=='adena':
                comparison=numeric_comparison(row,'adena',event)
                self.assertEqual(comparison['reviewed_digit'],'correct')
                if i in (1,3,4,6):self.assertEqual(comparison['paired'],'abstained')
            else:
                comparison=item_comparison(row,event)
                self.assertEqual(comparison['reviewed_yellow_name'],'correct' if i in (7,12,13) else 'abstained')
                self.assertEqual(comparison['yellow_context_alternate'],'abstained')
                self.assertEqual(comparison['reviewed_yellow_name'],comparison['yellow_profile']['reviewed_yellow_name'])
            results.append(dict(kind=event[0],status='compared',comparison=comparison))
        summary=reviewed_shape_summary(results)
        self.assertEqual(summary[0]['counts'],[dict(baseline='correct',alternate='correct',count=4),
                                              dict(baseline='abstained',alternate='correct',count=4)])
        self.assertEqual(summary[1]['counts'],[dict(baseline='abstained',alternate='correct',count=3),
                                              dict(baseline='abstained',alternate='abstained',count=1)])

    def test_summary_distinguishes_unavailable_and_unknown_counter_values(self):
        rows=[dict(kind='adena',status='compared',comparison={'paired':'wrong','reviewed_digit':'correct'}),
              dict(kind='adena',status='compared',comparison={'paired':'correct','reviewed_digit':'private'}),
              dict(kind='adena',status='unavailable',comparison={'paired':'correct','reviewed_digit':'correct'}),
              dict(kind='item',status='compared',comparison={'yellow_context_alternate':'abstained','reviewed_yellow_name':'wrong'}),
              dict(kind='xp',status='compared',comparison={'paired':'correct'}),
              dict(status='unlabelled')]
        summary=reviewed_shape_summary(rows)
        self.assertEqual([r['kind'] for r in summary],['adena','item'])
        self.assertEqual([r['comparable'] for r in summary],[1,1])
        self.assertEqual(summary[0]['counts'],[dict(baseline='correct',alternate='unavailable',count=1),
                                              dict(baseline='wrong',alternate='correct',count=1),
                                              dict(baseline='unavailable',alternate='unavailable',count=1)])
        self.assertEqual(summary[1]['counts'],[dict(baseline='abstained',alternate='wrong',count=1)])
        self.assertEqual(reviewed_shape_summary([]),[])
