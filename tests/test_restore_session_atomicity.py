"""Archive restoration must not partially replace the current session."""
import unittest
from collections import Counter
from unittest.mock import Mock,patch
from tracker import App
from review import ReviewQueue
from presentation_guard import PresentationGuard


class RestoreSessionAtomicityTests(unittest.TestCase):
    def fixture(self):
        app=App.__new__(App)
        app.running=False;app.pending=0
        app.session_id='current';app.session_date='old start'
        app.events=[('old','adena','You','Adena',5,0,'old')]
        app.raw=[('old','parsed','old')]
        app.totals=Counter({('You','Adena'):5})
        app.reviews=ReviewQueue();app.session_prices={'shot':'1'}
        app.party_members=['Previous'];app.party_periods=[]
        app.save_session=Mock(return_value=True);app.archive=Mock()
        app.party_status=Mock();app.status=Mock()
        app.clear_activity_log=Mock();app.clear_session_review_rows=Mock()
        app.append=Mock();app.refresh_totals=Mock();app.refresh_reviews=Mock()
        app.presentation_guard=PresentationGuard(Mock(),Mock())
        data=dict(start='new start',end='new end',complete=True,seconds=42,
                  events=[['new','adena','You','Adena',100,0,'new']],
                  raw=[['new','parsed','new']],reviews=[],next_review=1,gaps=0,
                  party_members=['Alice'],consumable_prices={'shot':'2'})
        app.archive.record.return_value=dict(kind='original',name='Selected',data=data)
        return app,data

    def test_missing_late_required_field_preserves_existing_state(self):
        app,data=self.fixture()
        before=dict(app.__dict__)
        del data['gaps']
        with patch('tracker.messagebox.showerror') as error:
            self.assertFalse(app.restore_session('selected'))
        error.assert_called_once()
        for name in ('session_id','session_date','events','raw','totals','reviews','session_prices','party_members'):
            self.assertIs(getattr(app,name),before[name])
        app.refresh_totals.assert_not_called()

    def test_malformed_optional_data_and_raw_rows_do_not_replace_session(self):
        for field,value in (('monster_kills',None),('raw',[['only one field']]),('party_periods',None)):
            app,data=self.fixture();data[field]=value
            with patch('tracker.messagebox.showerror') as error:
                self.assertFalse(app.restore_session('selected'))
            self.assertEqual(app.session_id,'current')
            self.assertEqual(app.totals['You','Adena'],5)
            self.assertEqual(app.party_members,['Previous'])
            error.assert_called_once()

    def test_display_failure_does_not_leave_mixed_session_state(self):
        app,data=self.fixture()
        app.party_status.set.side_effect=RuntimeError('display fault')
        app.refresh_totals.side_effect=RuntimeError('derived report fault')
        app.refresh_reviews.side_effect=RuntimeError('review display fault')
        self.assertTrue(app.restore_session('selected'))
        self.assertEqual(app.session_id,'selected')
        self.assertEqual(app.totals['You','Adena'],100)
        self.assertEqual(app.party_members,['Alice'])
        self.assertEqual(app.session_prices,{'shot':'2'})
        self.assertTrue(app._inbox_totals_dirty)
        self.assertTrue(app._inbox_reviews_dirty)
        app.status.set.assert_called_once()
        app.save_session.assert_called_once()
