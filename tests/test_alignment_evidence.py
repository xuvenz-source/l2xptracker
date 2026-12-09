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

    def test_batch_adapter_stores_only_valid_fixed_geometry_and_detaches_export(self):
        import numpy as np
        from ocr_evidence import BatchEvidence,capture_batch_provenance
        evidence=OcrEvidence()
        context=('2026-12-09T10:00:00',16,(14,3,False),True,85,345)
        row=np.zeros((14,345,3),np.uint8)
        adapter=BatchEvidence(evidence,((2,context),))
        adapter.record(row,('xp',),[],'xp_partial','fixture')
        evidence.record(row,('xp',),[],'xp_partial','legacy')
        entries,_=evidence.retained_entries()
        batch=entries[0][2]['capture_batch']
        self.assertEqual(batch,[dict(physical_rows=2,captured=context[0],configured_pitch=16,
            alignment=[14,3,False],bottom_clipped=True,height=85,width=345)])
        self.assertNotIn('capture_batch',entries[1][2])
        batch[0]['alignment'][0]=99
        self.assertEqual(evidence.retained_entries()[0][0][2]['capture_batch'][0]['alignment'][0],14)
        for segments in ((),((0,context),),((1,context),(1,context),(1,context)),
                         ((1,('2026-12-09T10:00:00',16,(14,14,True),True,85,345)),),
                         ((1,('private',16,(14,3,False),True,85,345)),)):
            self.assertIsNone(capture_batch_provenance(segments))

    def test_worker_uses_batch_evidence_without_leaking_to_following_legacy_job(self):
        import queue
        import numpy as np
        from unittest.mock import patch
        from tracker import App
        a=App.__new__(App);a.session_colours={'xp':'#FF00FF'}
        a.ocr_evidence=OcrEvidence();a.inbox=queue.Queue()
        rows=np.zeros((1,14,345,3),np.uint8)
        context=('2026-12-09T10:00:00',16,(14,3,False),True,85,345)
        jobs=queue.Queue()
        jobs.put(('first',rows,((1,context),)));jobs.put(('next',rows));jobs.put(None)
        def read(rows,colours,*,use_templates,evidence):
            evidence.record(rows[0],('xp',),[],'xp_partial','fixture')
            return []
        with patch('tracker.configured_ocr_rows',side_effect=read):
            a._worker_loop(jobs)
        entries,_=a.ocr_evidence.retained_entries()
        self.assertIn('capture_batch',entries[0][2])
        self.assertNotIn('capture_batch',entries[1][2])

    def test_unread_queue_discard_counts_provenance_bearing_jobs(self):
        import queue
        import numpy as np
        from worker_lifecycle import discard_unread_jobs
        jobs=queue.Queue();rows=np.zeros((2,14,345,3),np.uint8)
        jobs.put(('old',rows,((2,None),)));jobs.put(('next',rows[:1]));jobs.put(None)
        self.assertEqual(discard_unread_jobs(jobs),(2,3))
        self.assertTrue(jobs.empty())

    def test_offline_batch_geometry_consistency_is_not_a_recognition_vote(self):
        from reviewed_native_audit import capture_geometry_status
        from ocr_evidence import capture_batch_provenance
        context=('2026-12-09T10:00:00',16,(14,3,False),True,85,345)
        def sample(segments,physical=1):
            return dict(physical_rows=physical,capture_batch=capture_batch_provenance(segments))
        self.assertEqual(capture_geometry_status({},(14,345,3)),'legacy_unavailable')
        self.assertEqual(capture_geometry_status(sample(((2,context),)),(14,345,3)),'consistent')
        self.assertEqual(capture_geometry_status(sample(((1,context),(1,None)),2),(28,345,3)),'partial')
        self.assertEqual(capture_geometry_status(sample(((1,context),(1,context)),2),(28,345,3)),'consistent')
        self.assertEqual(capture_geometry_status(sample(((1,context),),2),(28,345,3)),'inconsistent')
        self.assertEqual(capture_geometry_status(sample(((2,context),)),(17,345,3)),'inconsistent')
        self.assertEqual(capture_geometry_status(sample(((2,context),)),(14,346,3)),'inconsistent')
        self.assertEqual(capture_geometry_status(sample(((100,context),)),(14,345,3)),'inconsistent')
        for malformed in (None,[],[{}],[{'physical_rows':True,'geometry':None}]):
            self.assertEqual(capture_geometry_status({'capture_batch':malformed},(14,345,3)),'invalid')
