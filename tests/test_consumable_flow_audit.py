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
