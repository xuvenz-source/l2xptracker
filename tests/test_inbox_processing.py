import queue,unittest
from collections import Counter
from unittest.mock import Mock,patch
from tracker import App
from review import ReviewQueue
from inbox_processing import drain_inbox,MAX_INBOX_ITEMS
from performance_stats import PerformanceStats

class InboxProcessingTests(unittest.TestCase):
    def test_fifo_bounded_without_loss(self):
        q=queue.Queue()
        for i in range(MAX_INBOX_ITEMS+3):q.put(i)
        self.assertEqual(list(drain_inbox(q)),list(range(MAX_INBOX_ITEMS)))
        self.assertEqual(list(drain_inbox(q)),list(range(MAX_INBOX_ITEMS,MAX_INBOX_ITEMS+3)))
        self.assertEqual(list(drain_inbox(q)),[])
    def test_consumer_failure_does_not_prefetch(self):
        q=queue.Queue()
        for i in range(3):q.put(i)
        for i in drain_inbox(q):
            self.assertEqual(i,0);break
        self.assertEqual(list(drain_inbox(q)),[1,2])
    def test_review_burst_and_completion_preserve_order(self):
        a=App.__new__(App)
        a.inbox=queue.Queue();a.reviews=ReviewQueue();a.events=[];a.raw=[];a.totals=Counter()
        a.gaps=0;a.pending=2;a.running=False;a.closing=False;a.session_id=None;a.started=None
        a.record_monster_context=Mock();a.update_drop_targets=Mock();a.refresh_totals=Mock()
        a.refresh_reviews=Mock();a.append=Mock();a.start_btn=Mock();a.status=Mock()
        for i in range(MAX_INBOX_ITEMS+2):a.inbox.put(('uncertain:adena',(str(i),'uncertain')))
        a.inbox.put(('line',('end','You have obtained 111 Adena.')))
        a.inbox.put(('done','capture'));a.inbox.put(('done','ocr'))
        a.process_inbox()
        self.assertEqual(len(a.reviews.pending),MAX_INBOX_ITEMS)
        self.assertEqual(a.pending,2);a.refresh_reviews.assert_called_once()
        self.assertEqual(a.totals['You','Adena'],0)
        a.process_inbox()
        self.assertEqual(len(a.reviews.pending),MAX_INBOX_ITEMS+2)
        self.assertEqual(a.pending,0);self.assertEqual(a.refresh_reviews.call_count,2)
        self.assertEqual(a.totals['You','Adena'],111)
        self.assertEqual([r.timestamp for r in a.reviews.pending.values()],[str(i) for i in range(MAX_INBOX_ITEMS+2)])
        self.assertTrue(a.inbox.empty())
    def test_backlog_diagnostics_do_not_retain_messages(self):
        p=PerformanceStats();p.observe_queue(12);p.observe_queue(4);p.observe_inbox(200);p.observe_inbox(8)
        p.record_drop(4);p.record_drop(2);p.record_ui_message();p.record_ui_message()
        r=p.report()
        self.assertEqual(r['chat_queue_peak_batches'],12)
        self.assertEqual(r['ui_inbox_peak_messages'],200)
        self.assertEqual(r['chat_queue_dropped_batches'],2)
        self.assertEqual(r['chat_queue_dropped_rows'],6)
        self.assertEqual(r['ui_messages_processed'],2)

    def test_abandoned_rows_are_separate_from_overflow_and_invalid_counts(self):
        stats=PerformanceStats()
        stats.record_drop(4)
        stats.record_unread_capture(2,5)
        stats.record_unread_capture(1,1)
        for args in ((0,1),(3,2),(1,-1),(True,2),(1,2.5)):
            stats.record_unread_capture(*args)
        report=stats.report()
        self.assertEqual(report['chat_queue_dropped_batches'],1)
        self.assertEqual(report['chat_queue_dropped_rows'],4)
        self.assertEqual(report['chat_queue_unread_batches'],3)
        self.assertEqual(report['chat_queue_unread_rows'],6)
