import unittest
from unittest.mock import Mock,patch
from globe_hud import GlobeHud
from hud_layout import geometry
from ornate_globe import render_globe,with_move_bar,MOVE_BAR_HEIGHT
from tracker import App

class GlobeMoveBarTests(unittest.TestCase):
    def globe(self):
        h=GlobeHud.__new__(GlobeHud)
        h.layout=geometry({},'HP GLOBE');h.editing=False;h.locked=True
        h.surface_key=None;h.preferred=(200,300);h.position=(300,400)
        h.shown=True;h.drag_context=((100,100,1000,700),{},None)
        h.hwnd=3;h.u=Mock();h.g=Mock();h.drag=None;h.placement=None
        h.press_handled=False;h.on_move=Mock();h.set_interactive=Mock()
        h.widget_values={'hp':('HP','89%'),'hp_fill':.89};h.opacity=92
        return h
    def test_move_bar_and_lock_without_position_jump(self):
        h=self.globe();self.assertFalse(h.wants_input((320,405)))
        h.begin_move()
        self.assertEqual(h.dimensions(),(120,120+MOVE_BAR_HEIGHT))
        self.assertEqual(h.preferred,(200,300-MOVE_BAR_HEIGHT))
        h.position=(300,400-MOVE_BAR_HEIGHT)
        self.assertTrue(h.wants_input((320,380)))
        self.assertFalse(h.wants_input((320,420)))
        h.handle_press((320,380))
        self.assertIsNotNone(h.drag)
        h.preferred=(250,310);h.position=(350,410)
        h.finish_drag();h.on_move.assert_not_called()
        h.press_handled=False
        h.handle_press((465,420))
        self.assertFalse(h.editing);self.assertTrue(h.locked)
        self.assertEqual(h.dimensions(),(120,120))
        h.on_move.assert_called_once_with((250,310+MOVE_BAR_HEIGHT))
        self.assertFalse(h.wants_input((365,450)))
        h.set_interactive.assert_called_with(False)
    def test_passive_finish_drag_preserves_callback_and_native_state(self):
        h=self.globe();callback=h.on_move
        from hud import Hud
        with patch.object(Hud,'finish_drag') as finish:
            for _ in range(25):h.finish_drag()
            finish.assert_not_called()
            self.assertIs(h.on_move,callback)
            h.drag=(1,2);h.editing=True
            finish.side_effect=RuntimeError('native release')
            with self.assertRaises(RuntimeError):h.finish_drag()
            finish.assert_called_once_with()
            self.assertIs(h.on_move,callback)
            callback.assert_not_called()

    def test_inactive_hud_does_not_collect_regions_but_still_updates(self):
        from collections import Counter
        a=App.__new__(App);a.hud=Mock(placement=None);a.api=Mock()
        a.player=Mock(widgets={});a.player.protected_all.return_value=({'left':1,'top':2,'width':3,'height':4},)
        a.active_seconds=60;a.target=Mock();a.region={};a.totals=Counter();a.kills=0
        a.pause_gate=Mock();a.pause_gate.snapshot.return_value=(False,)
        a.hud_enabled=Mock();a.root=Mock();a.move_btn=Mock()
        a.move_btn.cget.return_value='Move HUD in game'
        for running,visible,selecting in ((False,True,False),(True,False,False),(True,True,True),(True,True,False)):
            a.running=running;a.hud_enabled.get.return_value=visible;a.selecting=selecting
            a.hud.reset_mock();a.player.protected_all.reset_mock();a.root.reset_mock()
            App.hud_tick(a)
            active=running and visible and not selecting
            self.assertEqual(a.hud.update.call_args.args[3],active)
            self.assertEqual(a.hud.update.call_args.kwargs['protected'],a.player.protected_all.return_value if active else ())
            self.assertEqual(a.player.protected_all.call_count,int(active))
            self.assertEqual(a.root.after.call_args.args[0],25 if active else 150)

    def test_cancel_restores_saved_position(self):
        h=self.globe();h.begin_move();h.preferred=(20,30)
        h.cancel_placement()
        self.assertEqual(h.preferred,(200,300))
        self.assertFalse(h.editing);h.on_move.assert_not_called()
    def test_surface_changes_when_bar_toggled(self):
        h=self.globe()
        with patch('globe_hud.present') as show:
            h.present_surface();h.begin_move();h.present_surface()
            self.assertEqual(show.call_count,2)
            self.assertEqual(show.call_args.args[3].size,(120,146))
            h.end_move(False);h.present_surface()
            self.assertEqual(show.call_args.args[3].size,(120,120))
        art=render_globe('mp',80,.31,'31%')
        expanded=with_move_bar(art,'mp')
        self.assertEqual(expanded.crop((0,MOVE_BAR_HEIGHT,80,106)).tobytes(),art.tobytes())
    def test_menu_moves_only_selected_globe_without_shift_placement(self):
        a=App.__new__(App);a.hud=Mock();a.hud_enabled=Mock(get=Mock(return_value=True))
        a.hud_config=dict(show_vitals=True,vital_style='Globes',enabled=['hp','mp'])
        a.running=True;a.status=Mock()
        hp,mp=Mock(editing=False),Mock(editing=False);a.hud.globes={'hp':hp,'mp':mp}
        a.place_globe('hp')
        hp.begin_move.assert_called_once();hp.arm_placement.assert_not_called();mp.begin_move.assert_not_called()
        hp.editing=True;a.place_globe('hp')
        hp.end_move.assert_called_once_with(save=False)


    def test_globe_timings_only_for_changed_surface_and_retry_failure(self):
        from performance_stats import PerformanceStats
        h=self.globe();stats=PerformanceStats()
        with patch('globe_hud.performance',stats),patch('globe_hud.present') as show:
            h.present_surface()
            for _ in range(12):h.present_surface()
            show.assert_called_once()
            self.assertEqual(stats.report()['operations']['hud_globe_render']['calls'],1)
            h.widget_values['hp']=('HP','90%')
            show.side_effect=RuntimeError('presentation')
            with self.assertRaises(RuntimeError):h.present_surface()
            show.side_effect=None
            h.present_surface()
            h.release_press=Mock()
            h.hide()
            self.assertIsNone(h.surface_key)
            h.present_surface()
            h.wndproc(3,0x7E,0,0)
            self.assertIsNone(h.surface_key)
        ops=stats.report()['operations']
        self.assertEqual(ops['hud_globe_render']['calls'],4)
        self.assertEqual(ops['hud_globe_present']['calls'],4)
        self.assertEqual(ops['hud_globe_present']['errors'],1)

    def test_locked_globe_skips_pointer_but_retains_focus_and_placement_checks(self):
        from types import SimpleNamespace
        from hud import Hud,HudFrame
        h=self.globe();h.interactive=False;h.values=('—','—','—')
        h.native_drag=False;h.pause_pressed=False;h.native_released=False
        h.next_metric_paint=100
        h.key_down=Mock(return_value=False);h.cursor=Mock(return_value=(320,380))
        api=Mock();api.usable.return_value=True;api.pid.return_value=7
        api.foreground.return_value=1;api.geometry.return_value=(100,100,1000,700)
        target=SimpleNamespace(hwnd=1,pid=7,width=1000,height=700)
        h.u.GetSystemMetrics.return_value=1000
        h.cached_position=Mock(side_effect=lambda *args:h.position)
        with patch('hud.time.monotonic',return_value=10):
            Hud.update(h,api,target,{},True,60,10,20,frame=HudFrame())
            h.key_down.assert_not_called();h.cursor.assert_not_called()
            self.assertEqual(api.foreground.call_count,2)
            self.assertEqual(api.geometry.call_count,1)
            self.assertIsNone(h.last_mouse_down)
            h.cached_position.assert_called_once()
            h.begin_move()
            Hud.update(h,api,target,{},True,60,10,20,frame=HudFrame())
            h.key_down.assert_called_once_with(0x01);h.cursor.assert_called_once()
            self.assertEqual(api.foreground.call_count,4)

    def test_passive_pointer_never_skips_pending_interaction_cleanup(self):
        h=self.globe();h.interactive=False
        for key,value in (('native_drag',True),('press_handled',True),('pause_pressed',True),
                          ('native_released',True),('interactive',True),('drag',(1,2)),('placement',{})):
            with self.subTest(key=key):
                before=getattr(h,key,None);setattr(h,key,value)
                self.assertFalse(h.passive_pointer())
                setattr(h,key,before)
        self.assertTrue(h.passive_pointer())
