"""Atomic counter batches and bounded derived summaries."""
import unittest
from collections import Counter
from unittest.mock import patch
import experimental_tahoma as e
from native_item_shadow import counters as item_labels
from native_stack_shadow import counters as stack_labels
from native_shadow_summary import summarize


class NativeShadowSummaryTests(unittest.TestCase):
    def test_accepted_and_withheld_denominators_are_distinct(self):
        truth=('You','Iron Ore',1)
        wrong=('You','Iron Cre',1)
        counts=Counter()
        for profile in ('item','adena'):
            counts.update(item_labels(profile,dict(baseline=(None,'layout'),composition=(truth,'candidate')),truth))
            counts.update(item_labels(profile,dict(baseline=(wrong,'candidate'),composition=(None,'layout')),truth))
            counts.update(item_labels(profile,dict(baseline=(None,'layout'),composition=(truth,'candidate')),None))
            counts.update(item_labels(profile,dict(baseline=(None,'layout'),composition=(None,'layout')),None))
        stack=('You','Iron Ore',23)
        counts.update(stack_labels(dict(baseline=dict(candidate=None,quantity=23,reason='name_boundary'),
                                       composition=dict(candidate=stack,quantity=23,reason='candidate')),stack))
        counts.update(stack_labels(dict(baseline=dict(candidate=None,quantity=None,reason='layout'),
                                       composition=dict(candidate=None,quantity=23,reason='name_boundary')),None))
        counts['native_stack_composition_error']=1
        report=summarize(counts)['profiles']
        for profile in ('green_singular','yellow_singular'):
            r=report[profile];self.assertTrue(r['consistent'])
            self.assertEqual((r['completed'],r['accepted_controls'],r['withheld_rows']),(4,2,2))
            m=r['fields']['full']['modes']
            self.assertEqual(m['baseline']['accepted_abstentions'],1)
            self.assertEqual(m['baseline']['withheld_abstentions'],2)
            self.assertEqual(m['composition']['accepted_abstentions'],1)
            self.assertEqual(m['composition']['withheld_abstentions'],1)
        r=report['green_stack'];self.assertTrue(r['consistent']);self.assertEqual(r['errors'],1)
        self.assertEqual(r['fields']['full']['modes']['composition']['withheld_abstentions'],1)
        self.assertEqual(r['fields']['quantity']['modes']['composition']['withheld_abstentions'],0)
        self.assertNotIn('Iron Ore',str(report))

    def test_partial_old_or_invalid_snapshot_does_not_infer_abstentions(self):
        counts=Counter(item_labels('item',dict(baseline=(None,'layout'),composition=(None,'layout')),None))
        for bad in ('native_composition_item_cohort_withheld','native_composition_item_transition_both_abstain'):
            broken=counts.copy();del broken[bad]
            r=summarize(broken)['profiles']['green_singular']
            self.assertFalse(r['consistent'])
            self.assertIsNone(r['fields']['full']['modes']['baseline']['withheld_abstentions'])
        broken=counts.copy();broken['native_composition_item_cohort_withheld']=True
        self.assertFalse(summarize(broken)['profiles']['green_singular']['consistent'])
        empty=summarize({})['profiles']['green_stack']
        self.assertEqual(empty['completed'],0)
        self.assertTrue(empty['consistent'])

    def test_atomic_batch_logs_complete_snapshot_without_lock(self):
        labels=item_labels('item',dict(baseline=(None,'layout'),composition=(None,'layout')),None)
        snapshots=[]
        def log(message,snapshot):
            self.assertTrue(e._lock.acquire(blocking=False))
            try:snapshots.append(snapshot)
            finally:e._lock.release()
        with patch.object(e,'_counts',Counter({'other':98})),patch.object(e,'diagnostic',side_effect=log) as logger:
            e.count_many(labels)
            logger.assert_called_once()
            self.assertTrue(summarize(snapshots[0])['profiles']['green_singular']['consistent'])
            self.assertEqual(e.counters(),dict(Counter({'other':98})+Counter(labels)))
            e.count_many(())
            logger.assert_called_once()

    def test_report_uses_same_snapshot_for_counts_and_summary(self):
        labels=item_labels('adena',dict(baseline=(None,'layout'),composition=(None,'layout')),None)
        with patch.object(e,'counters',return_value=dict(Counter(labels))) as snapshot,patch.object(
                e,'candidates',return_value={}),patch.object(e,'known_shapes',return_value={}):
            r=e.report()
            snapshot.assert_called_once()
        self.assertEqual(r['native_composition_summary'],summarize(r['counts']))
