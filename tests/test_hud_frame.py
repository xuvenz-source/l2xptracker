import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from hud import Hud,HudFrame,rate_text
from hud_pair import HudPair


class HudFrameTests(unittest.TestCase):
    def test_metrics_and_desktop_shared_only_within_one_frame(self):
        frame=HudFrame()
        user=Mock()
        user.GetSystemMetrics.side_effect=lambda i:{76:0,77:0,78:1920,79:1080}[i]
        self.assertEqual(frame.desktop(user),dict(left=0,top=0,width=1920,height=1080))
        frame.desktop(user)
        self.assertEqual(user.GetSystemMetrics.call_count,4)
        with patch('hud.rate_text',wraps=rate_text) as fmt:
            a=frame.metrics(60,200,100,3,None,0,{})
            b=frame.metrics(60,200,100,3,None,0,{})
            self.assertIs(a,b)
            self.assertEqual(a[1],('12,000','6,000','180'))
            self.assertEqual(fmt.call_count,3)
            fresh=HudFrame().metrics(60,400,100,3,None,0,{})
            self.assertEqual(fresh[1][0],'24,000')
            self.assertEqual(fmt.call_count,6)

    def panel(self):
        h=Hud.__new__(Hud)
        h.hwnd=1;h.shown=True;h.position=(20,20);h.preferred=None
        h.layout=dict(cells=[('xp',0,0,10,10)],title='XP / SP')
        h.next_metric_paint=10
        h.widget_values={'xp':('EXP/H','old')}
        h.values=('old','old','old')
        h.paused=False;h.capture_state='SESSION ACTIVE';h.drag=None
        h.placement=None;h.native_drag=False
        for name in ('key_down','release_press','cursor','set_interactive','wants_input','cancel_placement','hide','protected','dimensions'):
            setattr(h,name,Mock())
        h.key_down.return_value=False;h.cursor.return_value=(100,100)
        h.protected.return_value=();h.dimensions.return_value=(100,50)
        h.u=Mock();h.u.GetSystemMetrics.return_value=1000
        return h

    def test_no_rate_calculation_before_paint_is_due(self):
        h=self.panel()
        api=Mock()
        api.usable.return_value=True;api.pid.return_value=7;api.foreground.return_value=1
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        frame=HudFrame()
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=5),patch.object(frame,'metrics',side_effect=AssertionError('premature metrics')):
            h.update(api,target,{},True,60,200,100,3,paused=True,frame=frame)
        self.assertTrue(h.paused)
        h.u.InvalidateRect.assert_called_once()
        self.assertEqual(api.foreground.call_count,2)
        h.key_down.assert_called_once_with(0x01)
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=10):
            h.update(api,target,{},True,60,200,100,3,paused=True,frame=HudFrame())
        self.assertEqual(h.widget_values,{'xp':('EXP/H','6,000')})

    def test_post_update_focus_loss_still_hides_panel(self):
        h=self.panel()
        api=Mock()
        api.usable.return_value=True;api.pid.return_value=7
        api.foreground.side_effect=[1,2]
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=5):
            h.update(api,target,{},True,60,200,100,3,frame=HudFrame())
        h.hide.assert_called_once()
        self.assertEqual(api.foreground.call_count,2)

    def test_pair_shares_frame_but_never_reuses_across_ticks(self):
        primary,loot=Mock(),Mock()
        primary.shown=loot.shown=False
        pair=HudPair(primary,loot)
        pair.configure_layout(dict(show_xp=True,show_loot=True))
        api=Mock();api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1)
        pair.update(api,target,{},True,60,100,200)
        first=primary.update.call_args.kwargs['frame']
        self.assertIs(first,loot.update.call_args.kwargs['frame'])
        pair.update(api,target,{},True,61,100,200)
        self.assertIsNot(first,primary.update.call_args.kwargs['frame'])


    def test_detached_globe_skips_empty_metric_paint_messages(self):
        h=self.panel();h.standalone_globe=True
        api=Mock()
        api.usable.return_value=True;api.pid.return_value=7;api.foreground.return_value=1
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=10):
            h.update(api,target,{},True,60,200,100,3,paused=True,frame=HudFrame())
        self.assertTrue(h.paused)
        self.assertEqual(h.widget_values,{'xp':('EXP/H','6,000')})
        h.u.InvalidateRect.assert_not_called()
        self.assertEqual(api.foreground.call_count,2)

    def test_supplemental_rates_are_lazy_and_shared_within_frame(self):
        frame=HudFrame()
        widgets=Mock(return_value={'loot':('LOOT/H','3,000'),'hp':('HP','89%')})
        self.assertEqual(frame.metrics(60,200,100,3,None,0,widgets)[2]['loot'],('LOOT/H','3,000'))
        self.assertEqual(frame.metrics(60,200,100,3,None,0,widgets)[2]['hp'],('HP','89%'))
        widgets.assert_called_once()
        widgets.return_value={'loot':('LOOT/H','4,000')}
        self.assertEqual(HudFrame().metrics(60,200,100,3,None,0,widgets)[2]['loot'],('LOOT/H','4,000'))
        self.assertEqual(widgets.call_count,2)
    
    def test_panel_input_poll_does_not_evaluate_supplemental_widgets(self):
        h=self.panel()
        api=Mock()
        api.usable.return_value=True;api.pid.return_value=7;api.foreground.return_value=1
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        widgets=Mock(return_value={})
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=5):
            h.update(api,target,{},True,60,200,100,3,widgets=widgets,frame=HudFrame())
        widgets.assert_not_called()
        self.assertEqual(api.foreground.call_count,2)
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=10):
            h.update(api,target,{},True,60,200,100,3,widgets=widgets,frame=HudFrame())
        widgets.assert_called_once()

    def test_hidden_hud_uses_idle_poll_interval_and_active_hud_keeps_40hz(self):
        from collections import Counter
        from tracker import App
        app=Mock()
        app.hud.placement=None
        app.player=None
        app.consumable_report={}
        app.hud_net_adena=False
        app.active_seconds=60
        app.totals=Counter()
        app.kills=0
        app.pause_gate.snapshot.return_value=(False,0)
        app.move_btn.cget.return_value='Move HUD in game'
        for running,enabled,selecting,active,interval in (
            (True,True,False,True,25),
            (True,False,False,False,150),
            (True,True,True,False,150),
            (False,True,False,False,150),
            (True,True,False,True,25),
        ):
            with self.subTest(running=running,enabled=enabled,selecting=selecting):
                app.running=running
                app.hud_enabled.get.return_value=enabled
                app.selecting=selecting
                App.hud_tick(app)
                self.assertEqual(app.hud.update.call_args.args[3],active)
                app.root.after.assert_called_with(interval,app.hud_tick)

    def test_fast_vitals_and_empty_controls_skip_all_farming_metrics(self):
        api=Mock()
        api.usable.return_value=True;api.pid.return_value=7;api.foreground.return_value=1
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        widgets=Mock(side_effect=AssertionError('farming widgets should not run'))
        frame=HudFrame()
        for cells,title,orb,expected in (
            ([],None,0,{}),
            ([('hp',0,0,10,10)],'HP / MP',0,{'hp':('HP','80%')}),
            ([('mp',0,0,10,10)],'MP GLOBE',120,{'mp':('MP','40%'),'mp_fill':.4}),
        ):
            with self.subTest(title=title):
                h=self.panel()
                h.layout=dict(cells=cells,title=title,orb_diameter=orb)
                vitals={'hp':('HP','80%'),'hp_fill':.8,'mp':('MP','40%'),'mp_fill':.4}
                with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=10),patch.object(frame,'metrics',side_effect=AssertionError('farming metrics should not run')):
                    h.update(api,target,{},True,60,200,100,3,widgets=widgets,frame=frame,vital_widgets=vitals)
                self.assertEqual(h.widget_values,expected)
        widgets.assert_not_called()

    def test_farming_panel_still_uses_shared_metrics_with_vital_widgets_present(self):
        h=self.panel()
        api=Mock()
        api.usable.return_value=True;api.pid.return_value=7;api.foreground.return_value=1
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        widgets=Mock(return_value={'hp':('HP','80%')})
        frame=HudFrame()
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=10):
            h.update(api,target,{},True,60,200,100,3,widgets=widgets,frame=frame,vital_widgets={'hp':('HP','80%')})
        self.assertEqual(h.widget_values,{'xp':('EXP/H','6,000')})
        widgets.assert_called_once()


    def test_background_preflight_uses_one_focus_query_and_preserves_hide_cleanup(self):
        primary,loot,main=(self.panel() for _ in range(3))
        pair=HudPair(primary,loot,main)
        pair.config=dict(show_xp=True,show_loot=True,show_vitals=False,vital_style='Bars',enabled=[])
        primary.placement={'seen':True}
        loot.placement={'seen':False}
        api=Mock()
        api.foreground.return_value=2
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        pair.update(api,target,{},True,60,100,200)
        api.foreground.assert_called_once_with()
        api.geometry.assert_not_called()
        api.usable.assert_not_called()
        api.pid.assert_not_called()
        for h in (primary,loot,main):
            h.hide.assert_called_once_with()
            h.key_down.assert_not_called()
        primary.cancel_placement.assert_called_once_with()
        loot.cancel_placement.assert_not_called()

    def test_positive_preflight_retains_each_native_guard_and_post_show_check(self):
        primary,loot=(self.panel() for _ in range(2))
        pair=HudPair(primary,loot)
        pair.config=dict(show_xp=True,show_loot=True,show_vitals=False,vital_style='Bars',enabled=[])
        api=Mock()
        api.usable.return_value=True
        api.pid.return_value=7
        api.geometry.return_value=(0,0,1000,700)
        api.foreground.return_value=2
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        pair.update(api,target,{},True,60,100,200)
        api.reset_mock()
        primary.hide.reset_mock()
        loot.hide.reset_mock()
        # Fresh poll admits the group, then each panel independently checks
        # foreground both before and after positioning.
        api.foreground.side_effect=[1,1,1,1,2]
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=5):
            pair.update(api,target,{},True,60,100,200)
        self.assertEqual(api.foreground.call_count,5)
        self.assertEqual(api.usable.call_count,2)
        self.assertEqual(api.pid.call_count,2)
        self.assertEqual(api.geometry.call_count,3)
        primary.hide.assert_not_called()
        loot.hide.assert_called_once_with()

    def test_focus_preflight_telemetry_counts_groups_not_panels_and_excludes_inactive(self):
        from performance_stats import PerformanceStats
        stats=PerformanceStats()
        primary,loot=(self.panel() for _ in range(2))
        pair=HudPair(primary,loot)
        pair.config=dict(show_xp=True,show_loot=True,show_vitals=False,vital_style='Bars',enabled=[])
        api=Mock();api.foreground.return_value=2
        api.usable.return_value=True;api.pid.return_value=7
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        with patch('hud_pair.performance',stats),patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=5):
            pair.update(api,target,{},False,60,100,200)
            pair.update(api,None,{},True,60,100,200)
            pair.update(api,target,{},True,60,100,200)
            api.foreground.return_value=1
            pair.update(api,target,{},True,60,100,200)
        report=stats.report()['hud_focus_preflight']
        self.assertEqual(report['active_group_polls'],2)
        self.assertEqual(report['foreground_rejections'],1)
        report['foreground_rejections']=99
        self.assertEqual(stats.report()['hud_focus_preflight']['foreground_rejections'],1)

    def test_single_visible_panel_avoids_peer_geometry_but_keeps_native_checks(self):
        primary,loot=(self.panel() for _ in range(2))
        loot.shown=False
        pair=HudPair(primary,loot)
        pair.config=dict(show_xp=True,show_loot=False,show_vitals=False,vital_style='Bars',enabled=[])
        api=Mock()
        api.usable.return_value=True;api.pid.return_value=7;api.foreground.return_value=1
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        protected=({'left':0,'top':0,'width':5,'height':5},)
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=5):
            pair.update(api,target,{},True,60,100,200,protected=protected)
        api.geometry.assert_called_once_with(1)
        api.usable.assert_called_once_with(1)
        api.pid.assert_called_once_with(1)
        self.assertEqual(api.foreground.call_count,3)
        self.assertEqual(primary.protected_regions,protected)
        primary.hide.assert_not_called()
        loot.hide.assert_called_once_with()

    def test_single_active_panel_still_protects_any_peer_left_visible(self):
        primary,loot=(self.panel() for _ in range(2))
        # A mocked cleanup that leaves a peer visible must not bypass its rect.
        pair=HudPair(primary,loot)
        pair.config=dict(show_xp=True,show_loot=False,show_vitals=False,vital_style='Bars',enabled=[])
        api=Mock()
        api.usable.return_value=True;api.pid.return_value=7;api.foreground.return_value=1
        api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=5):
            pair.update(api,target,{},True,60,100,200)
        self.assertEqual(api.geometry.call_count,2)
        self.assertEqual(primary.protected_regions,({'left':20,'top':20,'width':100,'height':50},))

    def test_main_totals_only_panel_skips_hourly_and_supplemental_metrics(self):
        from hud_layout import MAIN_TOTALS
        h=self.panel()
        h.layout=dict(cells=[(k,0,0,10,10) for k in MAIN_TOTALS],main_controls=True)
        api=Mock();api.usable.return_value=True;api.pid.return_value=7
        api.foreground.return_value=1;api.geometry.return_value=(0,0,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        widgets=Mock(side_effect=AssertionError('unneeded supplemental forecast'))
        frame=HudFrame()
        with patch('hud.hud_position',return_value=(20,20)),patch('hud.time.monotonic',return_value=10),patch(
                'hud.rate_text',side_effect=AssertionError('unneeded hourly rate')),patch.object(
                frame,'metrics',side_effect=AssertionError('unneeded full metrics')):
            h.update(api,target,{},True,60,2**60+1,100,3,consumable_cost=99,widgets=widgets,frame=frame)
        self.assertEqual(h.widget_values,dict(session_kills=('Session Kills:','3'),
            session_adena=('Session Adena:',f'{2**60+1:,}'),session_xp=('Session XP:','100')))
        widgets.assert_not_called()
        self.assertEqual(api.foreground.call_count,2)

    def test_totals_and_full_metrics_share_exact_values_within_one_frame(self):
        frame=HudFrame()
        totals=frame.totals(500,200,3)
        self.assertIs(frame.totals(500,200,3),totals)
        label,rates,widgets=frame.metrics(60,500,200,3,100,0,{})
        self.assertEqual(label,'NET ADENA/H')
        self.assertEqual(rates,('24,000','12,000','180'))
        self.assertEqual({k:widgets[k] for k in totals},totals)
        self.assertEqual(totals['session_adena'][1],'500')
        self.assertEqual(HudFrame().totals(600,200,3)['session_adena'][1],'600')
