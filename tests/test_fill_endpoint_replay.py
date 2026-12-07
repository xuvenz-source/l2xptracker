"""Historical coverage audit, not a gate promoting a new fill estimator."""
import unittest
import numpy as np
from fill_endpoint_replay import evaluate,run

class FillEndpointReplayTests(unittest.TestCase):
    def test_historical_cohorts_report_every_observation_and_deduplicate(self):
        report=run()
        self.assertEqual(report['observations'],51)
        rows=report['rows']
        self.assertEqual(sum(r['cohort']=='success' for r in rows),8)
        self.assertEqual(sum(r['production_compatible'] for r in rows),8)
        self.assertEqual(sum(not r['duplicate'] for r in rows),report['distinct_mask_claims'])
        self.assertLessEqual(report['distinct_paired_masks'],report['distinct_mask_claims'])
        self.assertLess(report['distinct_mask_claims'],51)
        self.assertEqual(sum(r['count'] for r in report['counts']),51)
        self.assertEqual(sum(r['count'] for r in report['distinct_counts']),report['distinct_mask_claims'])
        # A failure or abstention is a legitimate research finding. Do not
        # adjust thresholds to make this earlier cohort pass.
        print('HISTORICAL PAIRED ENDPOINT:',{k:v for k,v in report.items() if k!='rows'})

    def test_exact_repeat_and_different_claims_remain_distinguishable(self):
        mask=np.zeros((10,100),bool);mask[1:9,:30]=True
        shifted=mask.copy();shifted[:,29]=False
        records=[
            ('a',1,'success','mp',(30,100),(mask,mask)),
            ('b',2,'success','mp',(30,100),(mask.copy(),mask.copy())),
            ('b',3,'miss','mp',(70,100),(mask,mask)),
            ('b',4,'miss','mp',None,(mask,mask)),
            ('b',5,'success','hp',(30,100),(mask,mask)),
            ('b',6,'success','mp',(30,100),(shifted,shifted)),
        ]
        report=evaluate(records)
        self.assertEqual(report['observations'],6)
        self.assertEqual(report['distinct_mask_claims'],5)
        self.assertEqual(report['distinct_paired_masks'],3)
        self.assertEqual(report['multiple_numeric_claim_masks'],1)
        self.assertEqual([r['endpoint_status'] for r in report['rows']],
                         ['compatible','compatible','incompatible','numeric_unavailable','compatible','compatible'])
        self.assertEqual([r['duplicate'] for r in report['rows']],[False,True,False,False,False,False])
        self.assertEqual(report['rows'][0]['endpoint'],report['rows'][2]['endpoint'])

    def test_abstention_and_incompatible_estimate_are_not_conflated(self):
        blank=np.zeros((10,100),bool)
        report=evaluate([('a',1,'miss','mp',(20,100),(blank,blank))])
        row=report['rows'][0]
        self.assertEqual(row['endpoint_status'],'endpoint_abstained')
        self.assertEqual(row['reason'],'weak_anchor')
        self.assertIsNone(row['endpoint'])
