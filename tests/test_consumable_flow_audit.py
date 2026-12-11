import unittest
from unittest.mock import patch
import numpy as np
from consumable_flow_audit import ConsumableFlowAudit, OUTCOMES
from ocr_evidence import OcrEvidence, BatchEvidence
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS

SHOT = ('consumable', 'You', 'Soulshot: D Grade', 1, 0)


class ConsumableFlowAuditTests(unittest.TestCase):
    def test_repeated_accepted_decisions_are_independent(self):
        audit = ConsumableFlowAudit()
        for _ in range(10):
            audit.observe_outcome(('consumable',), 'template_line', SHOT, 'native')
        result = audit.report()
        self.assertEqual(result['recognition_decisions'], 10)
        self.assertEqual(result['outcomes']['accepted_native'], 10)

    def test_all_outcome_categories_and_shared_hue_exclusion(self):
        audit = ConsumableFlowAudit()
        for kind, event, engine in (
            ('template_line', SHOT, 'small'), ('line', SHOT, 'ocr'),
            ('line', SHOT, 'recovery'), ('line', SHOT, 'unexpected'),
            ('uncertain:consumable', SHOT, 'review'),
            ('line', ('item', 'You', 'Other', 1, 0), 'ocr'),
            (None, None, None)):
            audit.observe_outcome(('consumable',), kind, event, engine)
        audit.observe_outcome(('consumable', 'other'), 'line', SHOT, 'ocr')
        self.assertEqual(audit.report()['outcomes'], dict.fromkeys(OUTCOMES, 1))

    def test_cadence_buckets_and_invalid_values(self):
        audit = ConsumableFlowAudit()
        self.assertIsNone(audit.report()['max_interval_ms'])
        for seconds in (.05, .075, .1, .25, .5, .7, None, -1, float('nan'), float('inf'), 'bad'):
            audit.observe_interval(seconds)
        report = audit.report()
        self.assertEqual(report['interval_samples'], 6)
        self.assertEqual(list(report['intervals'].values()), [1]*6)
        self.assertEqual(report['max_interval_ms'], 700)
        report['outcomes']['review'] = 99
        self.assertEqual(audit.report()['outcomes']['review'], 0)

    @patch('consumable_flow_audit.row_group', side_effect=[('consumable',), ('item',), ('consumable',), ('consumable',)])
    def test_actual_queue_rows_and_drops(self, group):
        audit = ConsumableFlowAudit()
        rows = np.zeros((3, 16, 120, 3), dtype=np.uint8)
        audit.observe_queue(rows, CUSTOM_COLOURS, True)
        audit.observe_queue(rows[:1], CUSTOM_COLOURS, False)
        counts = audit.report()['capture_decisions']
        self.assertEqual(counts['queued_rows'], 3)
        self.assertEqual(counts['queued_consumable_colour_rows'], 2)
        self.assertEqual(counts['queued_consumable_before_job_end'], 1)
        self.assertEqual(counts['dropped_rows'], 1)
        self.assertEqual(counts['dropped_consumable_colour_rows'], 1)
        self.assertEqual(counts['dropped_consumable_before_job_end'], 0)
        self.assertEqual(audit.report()['recognition_decisions'], 0)

    def test_capture_decisions_separate_baselines_from_overlap_failures(self):
        audit = ConsumableFlowAudit()
        audit.observe_frame(6, None, stable=False, reused=False, fast_requested=True, baseline=True)
        audit.observe_frame(6, None, stable=False, reused=False, fast_requested=False)
        audit.observe_frame(6, 0, stable=True, reused=True, fast_requested=True)
        audit.observe_frame(10, 3, stable=True, reused=False, fast_requested=False)
        counts = audit.report()['capture_decisions']
        self.assertEqual(counts['active_frames'], 4)
        self.assertEqual(counts['baseline_frames'], 1)
        self.assertEqual(counts['no_overlap_frames'], 1)
        self.assertEqual(counts['zero_shift_frames'], 1)
        self.assertEqual(counts['positive_shift_frames'], 1)
        self.assertEqual(counts['incoming_row_candidates'], 3)
        self.assertEqual(counts['short_panel_frames'], 3)
        self.assertEqual(counts['other_panel_frames'], 1)
        self.assertEqual(counts['fast_requested_frames'], 2)
        self.assertEqual(counts['exact_rgb_reuse_frames'], 1)

    def test_continuity_reasons_are_nonexclusive_and_resync_is_not_a_use(self):
        audit=ConsumableFlowAudit()
        stable=dict(baseline=False,confirmed=True,clipped=False,returning=False,
                    recovering=False,rect_changed=False,measured=False,context_changed=False,resynced=False)
        audit.observe_continuity(**stable)
        audit.observe_continuity(**dict(stable,baseline=True,confirmed=False,measured=True))
        audit.observe_continuity(**dict(stable,clipped=True,returning=True,recovering=True,
                                       rect_changed=True,context_changed=True,resynced=True))
        report=audit.report()
        self.assertEqual(report['schema'],3)
        self.assertTrue(all(x==1 for x in report['continuity_exclusions'].values()))
        self.assertEqual(report['recognition_decisions'],0)
        self.assertEqual(report['capture_decisions']['incoming_row_candidates'],0)
        report['continuity_exclusions']['resynchronised']=99
        self.assertEqual(audit.report()['continuity_exclusions']['resynchronised'],1)

    @patch('consumable_flow_audit.row_group', side_effect=ValueError('bad frame'))
    def test_capture_audit_failure_is_contained(self, group):
        audit = ConsumableFlowAudit()
        audit.observe_queue(np.zeros((1, 16, 120, 3)), CUSTOM_COLOURS, True)
        self.assertEqual(audit.report()['capture_decisions']['audit_errors'], 1)

    def test_batch_adapter_preserves_session_audit_identity(self):
        evidence = OcrEvidence()
        batch = BatchEvidence(evidence, ((1, None),))
        self.assertIs(batch.consumable_flow, evidence.consumable_flow)
        self.assertIsNot(OcrEvidence().consumable_flow, evidence.consumable_flow)

    @patch('tracker.row_group', return_value=('consumable',))
    @patch('tracker.row_palette_mask', return_value=None)
    def test_no_mask_is_counted_without_creating_event(self, mask, group):
        evidence = OcrEvidence()
        row = np.zeros((16, 120, 3), dtype=np.uint8)
        self.assertEqual(list(configured_ocr_rows([row], CUSTOM_COLOURS, evidence=evidence)), [])
        self.assertEqual(evidence.consumable_flow.report()['outcomes']['no_output'], 1)

    @patch('tracker.row_group', return_value=('consumable',))
    @patch('tracker.row_palette_mask', return_value=np.ones((16, 120), dtype=bool))
    @patch('tracker.single_ocr', return_value='Use Soulshot: D-Grade.')
    def test_identical_rows_emit_independent_accepted_events(self, ocr, mask, group):
        evidence = OcrEvidence()
        row = np.zeros((16, 120, 3), dtype=np.uint8)
        rows = [row.copy() for _ in range(3)]
        observed = list(configured_ocr_rows(rows, CUSTOM_COLOURS, evidence=evidence))
        self.assertEqual(observed, [('line', 'Use Soulshot: D-Grade.')]*3)
        self.assertEqual(evidence.consumable_flow.report()['outcomes']['accepted_ocr'], 3)
        self.assertEqual(ocr.call_count, 6)


if __name__ == '__main__':
    unittest.main()
