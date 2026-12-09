"""Synthetic dashboard presentation parity and retry checks."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from appearance import ProgressRing,RateTrend

class ProgressPresentationTests(unittest.TestCase):
    def ring(self):
        return SimpleNamespace(data=('10','25%','100','1h'),sp=Mock(),eta=Mock(),redraw=Mock())

    def test_progress_labels_do_not_rebuild_ring(self):
        ring=self.ring()
        ProgressRing.update_metrics(ring,'10','25%','200','1h')
        ring.sp.set.assert_called_once_with('Session SP   200')
        ring.eta.set.assert_not_called()
        ring.redraw.assert_not_called()
        ProgressRing.update_metrics(ring,'10','25%','200','45m')
        ring.eta.set.assert_called_once_with('Next level   45m')
        ring.redraw.assert_not_called()
        ProgressRing.update_metrics(ring,'11','1%','200','45m')
        ring.redraw.assert_called_once()
        self.assertEqual(ring.data,('11','1%','200','45m'))
        ProgressRing.update_metrics(ring,'11','1%','200','45m')
        ring.redraw.assert_called_once()
        ring.sp.set.assert_called_once()
        ring.eta.set.assert_called_once()

    def test_progress_failed_label_retries_even_if_values_unchanged(self):
        ring=self.ring()
        ring.sp.set.side_effect=[RuntimeError('Tcl failure'),None]
        with self.assertRaises(RuntimeError):
            ProgressRing.update_metrics(ring,'10','25%','200','45m')
        self.assertTrue(ring._metric_redraw_pending)
        ProgressRing.update_metrics(ring,'10','25%','200','45m')
        self.assertFalse(ring._metric_redraw_pending)
        self.assertEqual(ring.sp.set.call_count,2)
        ring.eta.set.assert_called_once_with('Next level   45m')
        ring.redraw.assert_called_once()

    def test_failed_canvas_retries_with_latest_values(self):
        ring=self.ring()
        ring.redraw.side_effect=[RuntimeError('paint failure'),None]
        with self.assertRaises(RuntimeError):
            ProgressRing.update_metrics(ring,'11','0%','101','1h')
        ProgressRing.update_metrics(ring,'10','25%','100','1h')
        self.assertEqual(ring.data,('10','25%','100','1h'))
        self.assertFalse(ring._metric_redraw_pending)
        self.assertEqual(ring.redraw.call_count,2)

    def test_trend_failed_paint_does_not_duplicate_sample(self):
        trend=SimpleNamespace(key=None,points=[],extended=True,redraw=Mock(side_effect=[RuntimeError('paint failure'),None]))
        with self.assertRaises(RuntimeError):
            RateTrend.sample(trend,'session',30,100,True,20,3,10,2)
        self.assertEqual(len(trend.points),1)
        self.assertTrue(trend._sample_redraw_pending)
        RateTrend.sample(trend,'session',30,100,True,20,3,10,2)
        self.assertEqual(len(trend.points),1)
        self.assertFalse(trend._sample_redraw_pending)
        self.assertEqual(trend.redraw.call_count,2)
        RateTrend.sample(trend,'session',31,100,True,20,3,10,2)
        self.assertEqual(trend.redraw.call_count,2)

    def test_trend_reset_retries_without_reinstating_old_points(self):
        trend=SimpleNamespace(key='old',points=[(30,1,2,3)],extended=False,redraw=Mock(side_effect=[RuntimeError('paint failure'),None]))
        with self.assertRaises(RuntimeError):
            RateTrend.sample(trend,'new',0,0,False)
        self.assertEqual(trend.points,[])
        RateTrend.sample(trend,'new',0,0,False)
        self.assertEqual(trend.points,[])
        self.assertEqual(trend.key,'new')
        self.assertFalse(trend._sample_redraw_pending)


class SharedRateTests(unittest.TestCase):
    def views(self):
        from prestige_dashboard import PrestigeCards,SessionPanel
        cards=PrestigeCards.__new__(PrestigeCards)
        cards.values=[Mock() for _ in range(4)]
        cards.totals=[Mock() for _ in range(4)]
        panel=SessionPanel.__new__(SessionPanel)
        panel.values={k:Mock() for k in ('xp','sp','adena','loot','xp_rate','sp_rate','adena_rate','net','kills')}
        return cards,panel

    def test_shared_and_standalone_outputs_identical_with_fewer_formats(self):
        from decimal import Decimal
        from unittest.mock import patch
        from history import rate
        from prestige_dashboard import GrossRateFrame
        for seconds in (0,.125,60,61.4,Decimal('60.01')):
            with self.subTest(seconds=seconds):
                cards,panel=self.views()
                def render(shared):
                    frame=GrossRateFrame(seconds,200,12,100) if shared else None
                    cards.update_metrics(seconds,100,200,2,sp=12,loot=3,types=1,gross_rates=frame)
                    panel.update_metrics(seconds,200,12,100,3,2,Decimal('12.50'),1,gross_rates=frame)
                with patch('prestige_dashboard.rate',wraps=rate) as fmt,patch('prestige_dashboard.set_text') as write:
                    render(False);expected=write.call_args_list[:]
                    self.assertEqual(fmt.call_count,8 if seconds>0 else 5)
                    cards,panel=self.views()
                    # Compare rendered strings, not distinct widget identities.
                    fmt.reset_mock();write.reset_mock()
                    render(True)
                    self.assertEqual([c.args[1] for c in write.call_args_list],[c.args[1] for c in expected])
                    self.assertEqual(fmt.call_count,5)
                    fmt.reset_mock();write.reset_mock()
                    render(True)
                    fmt.assert_not_called();write.assert_not_called()

    def test_failed_format_is_not_cached_and_context_change_recomputes(self):
        from decimal import Decimal,localcontext
        from unittest.mock import patch
        from history import rate
        from prestige_dashboard import GrossRateFrame
        frame=GrossRateFrame(Decimal('61'),200,12,100)
        with patch('prestige_dashboard.rate',side_effect=RuntimeError('format failure')):
            with self.assertRaises(RuntimeError):frame.get()
        self.assertIsNone(frame.snapshot)
        with patch('prestige_dashboard.rate',wraps=rate) as fmt:
            first=frame.get();self.assertIs(frame.get(),first)
            self.assertEqual(fmt.call_count,3)
            with localcontext() as ctx:
                ctx.prec=8
                self.assertEqual(frame.get(),tuple(rate(n,Decimal('61')) for n in (200,12,100)))
                self.assertEqual(fmt.call_count,6)
            self.assertEqual(frame.get(),first)
            self.assertEqual(fmt.call_count,9)

    def test_app_shares_frame_between_real_views(self):
        from collections import Counter
        from unittest.mock import patch
        from history import rate
        from tracker import App
        app=App.__new__(App);app.dashboard,app.session_panel=self.views()
        app.events=[];app.totals=Counter({('You','XP / SP'):200,('You','SP'):12,('You','Adena'):100})
        app.started=0;app.running=True;app.active_seconds=60;app.kills=2;app.gaps=0
        app.reviews=SimpleNamespace(pending=[]);app.pause_gate=Mock()
        app.pause_gate.snapshot.return_value=(False,0)
        app.stats=Mock();app.consumable_report={'cost':20,'unpriced':1}
        app.update_drop_targets=Mock();app.current_party_report=Mock(return_value={'estimated_party':None})
        app.present=lambda name,fn,*args,**kw:fn(*args,**kw)
        with patch('prestige_dashboard.rate',wraps=rate) as fmt,patch('prestige_dashboard.set_text'):
            app.refresh_live_presentation();self.assertEqual(fmt.call_count,5)
            app.refresh_live_presentation();self.assertEqual(fmt.call_count,5)
            app.active_seconds=61;app.refresh_live_presentation();self.assertEqual(fmt.call_count,10)

    def test_failed_view_write_does_not_commit_or_invalidate_other_view(self):
        from unittest.mock import patch
        from history import rate
        from prestige_dashboard import GrossRateFrame
        cards,panel=self.views()
        frame=GrossRateFrame(60,200,12,100)
        with patch('prestige_dashboard.rate',wraps=rate) as fmt,patch('prestige_dashboard.set_text') as write:
            cards.update_metrics(60,100,200,2,sp=12,gross_rates=frame)
            write.side_effect=RuntimeError('Tcl failure')
            with self.assertRaises(RuntimeError):
                panel.update_metrics(60,200,12,100,0,2,gross_rates=frame)
            write.side_effect=None
            panel.update_metrics(60,200,12,100,0,2,gross_rates=frame)
            self.assertEqual(fmt.call_count,5)
            self.assertFalse(panel._rates_pending)
            self.assertFalse(cards._rates_pending)
