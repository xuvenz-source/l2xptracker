import unittest
from datetime import datetime,timedelta,timezone
from audit_gui_resources import audit

def row(seconds,gdi,user,*,ms=500,state='tracking'):
    stamp=datetime(2026,12,8,tzinfo=timezone.utc)+timedelta(seconds=seconds)
    return dict(at=stamp.isoformat(),interval_ms=ms,gui_objects=[gdi,user],
                state=state,capture_state='CHAT HIDDEN',hud_enabled=True,globes_configured=True)

def report(rows):
    return dict(samples=rows,gui_resource_columns=['gdi_objects','user_objects'])

class GuiAuditTests(unittest.TestCase):
    def test_changes_are_ranked_without_bridging_missing_or_clock_gaps(self):
        r=audit(report([row(0,10,100),row(.5,10,157),row(1,11,None),
                        row(1.5,12,180),row(2,12,175,state='paused'),
                        row(5,12,200),row(5.5,12,201)]))
        user=r['handles']['user_objects']
        self.assertEqual((user['valid_samples'],user['missing_samples'],user['unpaired_endpoints']),(6,1,3))
        self.assertEqual((user['increases'],user['decreases'],user['net_observed_change']),(2,1,101))
        self.assertEqual([e['delta'] for e in user['largest_changes']],[57,-5,1])
        self.assertFalse(user['largest_changes'][1]['same_context'])
        self.assertEqual(r['handles']['gdi_objects']['increases'],2)

    def test_old_schema_no_handles_and_bounded_events(self):
        self.assertFalse(audit(dict(samples=[]))['available'])
        r=audit(report([row(i*.5,10,100+i) for i in range(100)]))
        self.assertEqual(len(r['handles']['user_objects']['largest_changes']),16)
        self.assertEqual(r['handles']['user_objects']['increases'],99)
        with self.assertRaises(ValueError):audit(dict(samples=[],gui_resource_columns=['user_objects']*2))
