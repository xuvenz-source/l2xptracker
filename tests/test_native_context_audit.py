import unittest
from types import SimpleNamespace
from native_context_audit import NativeContextAudit


class NativeContextAuditTests(unittest.TestCase):
    def setUp(self):self.a=NativeContextAudit()
    def observe(self,context,receipt,*,status='no_rows',valid=True,rows=0,revision=0,epoch=1,generation=0,now=None):
        poll=SimpleNamespace(status='frame' if receipt is not None else 'no_new_frame',epoch=epoch,
            batch=SimpleNamespace(received_at=receipt,generation=generation))
        self.a.observe(context,status,poll,revision,valid,rows,receipt if now is None else now)
    def test_context_timing_and_rows_are_independent(self):
        self.observe('focused',1.,rows=2)
        self.observe('focused',1.1)
        self.observe('background_obstructed',1.2,rows=3)
        self.observe('background_obstructed',None,now=1.25)
        self.observe('background_obstructed',1.3)
        result=self.a.report()['contexts']
        self.assertEqual(result['focused']['validated_receipt_seconds'],.1)
        self.assertEqual(result['background_obstructed']['validated_receipt_seconds'],.1)
        self.assertEqual(result['focused']['physical_rows_offered'],2)
        self.assertEqual(result['background_obstructed']['physical_rows_offered'],3)
        self.assertEqual(result['background_visible']['steps'],0)

    def test_gaps_revisions_epochs_generations_and_stale_receipts_break_time(self):
        self.observe('focused',1.)
        self.observe('focused',1.1,status='row_gap',valid=False)
        self.observe('focused',1.2)
        self.observe('focused',1.3,revision=1)
        self.observe('focused',1.4,revision=1,epoch=2)
        self.observe('focused',1.5,revision=1,epoch=2,generation=1)
        self.observe('focused',1.6,revision=1,epoch=2,generation=1,now=2.3)
        self.observe('focused',2.4,revision=1,epoch=2,generation=1)
        self.observe(None,2.5,rows=99)
        self.observe('focused',2.6,revision=1,epoch=2,generation=1)
        self.observe('focused',2.7,revision=1,epoch=2,generation=1)
        r=self.a.report()['contexts']
        self.assertEqual(r['focused']['validated_receipt_seconds'],.1)
        self.assertEqual(r['unverified']['physical_rows_offered'],0)
        self.assertEqual(r['focused']['status_row_gap'],1)

    def test_snapshot_is_detached_and_nonadvancing_receipts_do_not_add_time(self):
        self.observe('focused',1.)
        first=self.a.report()
        self.observe('focused',1.)
        self.observe('focused',1.1)
        self.assertEqual(first['contexts']['focused']['steps'],1)
        r=self.a.report()['contexts']['focused']
        self.assertEqual(r['nonadvancing_receipts'],1)
        self.assertEqual(r['validated_receipt_seconds'],0.)

if __name__=='__main__':unittest.main()
