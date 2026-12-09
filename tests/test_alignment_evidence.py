import unittest
from ocr_evidence import OcrEvidence

class AlignmentEvidenceTests(unittest.TestCase):
    def test_repeated_measurements_group_without_losing_adoption_changes(self):
        evidence=OcrEvidence()
        for _ in range(3):evidence.record_alignment(16,(14,3,True),(14,3,True),True,(120,345))
        evidence.record_alignment(16,(17,14,True),(17,14,True),False,(120,345))
        evidence.record_alignment(16,(14,3,False),(17,14,True),False,(120,345))
        report=evidence.alignment_report()
        self.assertEqual(report['total_observations'],5)
        self.assertEqual(report['retained_transitions'],3)
        self.assertEqual([r['observations'] for r in report['transitions']],[3,1,1])
        self.assertEqual(report['transitions'][2]['measured'],[14,3,False])
        self.assertEqual(report['transitions'][2]['adopted'],[17,14,True])
        report['transitions'][0]['measured'][0]=99
        self.assertEqual(evidence.alignment_report()['transitions'][0]['measured'],[14,3,True])

    def test_history_bound_and_invalid_measurements(self):
        evidence=OcrEvidence()
        for i in range(100):
            evidence.record_alignment(16,(17,i%17,True),(17,i%17,True),False,(120,345))
        report=evidence.alignment_report()
        self.assertEqual(report['total_observations'],100)
        self.assertEqual(report['retained_transitions'],64)
        self.assertEqual(report['transitions'][0]['measured'],[17,36%17,True])
        for args in ((16,None,(17,0,True),False,(120,345)),
                     (16,(17,17,True),(17,0,True),False,(120,345)),
                     (16,(17,0,1),(17,0,True),False,(120,345)),
                     (16,(17,0,True),(17,0,True),False,(-1,-1)),
                     (16,(17,0,True),(17,0,True),False,(1001,1001))):
            evidence.record_alignment(*args)
        self.assertEqual(evidence.alignment_report(),report)
