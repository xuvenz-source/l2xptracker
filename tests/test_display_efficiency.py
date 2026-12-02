import unittest
from unittest.mock import Mock
from tracker import App


class DisplayEfficiencyTests(unittest.TestCase):
    def test_log_prunes_display_only_and_respects_scroll(self):
        app=App.__new__(App)
        app.log=Mock()
        app.log.yview.return_value=(.2,.4)
        app.log.index.return_value='5502.0'
        app.raw=[('t','parsed','old')]
        app.events=[('t','adena','You','Adena',10,0,'old')]
        app.append('WARNING: sample')
        app.log.delete.assert_called_once_with('1.0','502.0')
        app.log.see.assert_not_called()
        app.log.insert.assert_called_once_with('end','WARNING: sample\n',('review',))
        self.assertEqual(len(app.raw),1)
        self.assertEqual(len(app.events),1)
        self.assertEqual(app.log.config.call_args_list[-1].kwargs,{'state':'disabled'})

    def test_log_follows_bottom_without_pruning_small_log(self):
        app=App.__new__(App)
        app.log=Mock()
        app.log.yview.return_value=(.9,1.0)
        app.log.index.return_value='12.0'
        app.append('✓ reward')
        app.log.see.assert_called_once_with('end')
        app.log.delete.assert_not_called()

    def test_log_insert_failure_restores_read_only_state(self):
        app=App.__new__(App)
        app.log=Mock()
        app.log.yview.return_value=(0,1)
        app.log.insert.side_effect=RuntimeError('simulated error')
        with self.assertRaises(RuntimeError):
            app.append('reward')
        self.assertEqual(app.log.config.call_args_list[-1].kwargs,{'state':'disabled'})

    def test_idle_hud_without_native_window_uses_slower_poll(self):
        app=App.__new__(App)
        app.hud=None;app.api=None;app.running=False
        app.root=Mock();app.move_btn=Mock()
        app.move_btn.cget.return_value='Move HUD in game'
        app.hud_tick()
        app.move_btn.config.assert_not_called()
        app.root.after.assert_called_once_with(150,app.hud_tick)

    def test_active_hud_retains_poll_cadence(self):
        app=App.__new__(App)
        app.hud=Mock();app.hud.placement=None
        # A genuinely active HUD needs a native API and enabled setting.
        from collections import Counter
        app.api=Mock();app.running=True;app.root=Mock();app.move_btn=Mock()
        app.hud_enabled=Mock();app.hud_enabled.get.return_value=True
        app.selecting=False;app.active_seconds=60;app.totals=Counter();app.kills=0
        app.target=None;app.region=None;app.pause_gate=Mock()
        app.pause_gate.snapshot.return_value=(False,0)
        app.move_btn.cget.return_value='Cancel HUD move'
        app.hud_tick()
        app.move_btn.config.assert_called_once_with(text='Move HUD in game')
        app.root.after.assert_called_once_with(25,app.hud_tick)

    def test_running_without_native_api_is_not_an_active_overlay(self):
        app=App.__new__(App)
        app.hud=Mock();app.hud.placement=None
        app.api=None;app.running=True;app.root=Mock();app.move_btn=Mock()
        app.move_btn.cget.return_value='Move HUD in game'
        app.hud_tick()
        app.hud.update.assert_not_called()
        app.root.after.assert_called_once_with(150,app.hud_tick)

    def test_activity_filters_only_change_tag_visibility(self):
        app=App.__new__(App);app.log=Mock();app.activity_filter=Mock()
        app.log.yview.return_value=(0,1)
        app.raw=[('t','parsed','old')];app.events=[('t','adena','You','Adena',10,0,'old')]
        for label,selected in App.ACTIVITY_FILTERS.items():
            app.log.reset_mock();app.activity_filter.get.return_value=label
            app.filter_activity_log()
            self.assertEqual(app.log.tag_configure.call_count,3)
            for tag in ('accepted','review','ignored'):
                app.log.tag_configure.assert_any_call(tag,elide=selected is not None and tag!=selected)
            app.log.delete.assert_not_called()
            app.log.insert.assert_not_called()
        self.assertEqual(len(app.raw),1)
        self.assertEqual(len(app.events),1)

    def test_activity_filter_retains_hidden_messages_in_real_text_widget(self):
        import tkinter as tk
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No display')
        try:
            root.withdraw()
            app=App.__new__(App)
            app.log=tk.Text(root,state='disabled')
            app.activity_filter=tk.StringVar(master=root,value='All messages')
            app.filter_activity_log()
            app.append('✓ accepted')
            app.append('WARNING: review')
            app.append('  ignored')
            original=app.log.get('1.0','end-1c')
            app.activity_filter.set('Accepted rewards');app.filter_activity_log()
            app.append('WARNING: new review')
            self.assertEqual(app.log.get('1.0','end-1c'),original+'WARNING: new review\n')
            self.assertEqual(str(app.log.tag_cget('review','elide')),'1')
            self.assertEqual(str(app.log.tag_cget('accepted','elide')),'0')
            app.activity_filter.set('All messages');app.filter_activity_log()
            self.assertEqual(str(app.log.tag_cget('review','elide')),'0')
            self.assertEqual(str(app.log.cget('state')),'disabled')
        finally:root.destroy()
