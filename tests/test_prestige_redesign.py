import unittest,tkinter as tk
from collections import Counter
from tkinter import ttk
from unittest.mock import Mock,patch
from appearance import Appearance
from prestige_dashboard import PrestigeCards,PrestigeTrend,SessionPanel,RecentLoot,personal_loot,recent_loot,compact_number

class PrestigeRedesignTests(unittest.TestCase):
    def test_personal_loot_and_recent_rows(self):
        self.assertEqual(personal_loot(Counter({('You','Adena'):100,('You','XP / SP'):200,('You','SP'):10,('You','Suede'):2,('Alpha','Suede'):5})),(2,1))
        rows=[('t','item','You','Suede',2,0,''),('t','consumable','You','Shot',1,0,''),('t','adena','Alpha','Adena',55,0,'')]
        self.assertEqual(recent_loot(rows),[('Alpha · Adena',55),('Suede',2)])
        self.assertEqual(compact_number(24893560),'24.89 M')
    def test_gradient_geometry(self):
        from prestige_art import gradient_bands,mix
        self.assertEqual(mix('#000000','#FFFFFF',.5),'#808080')
        bands=gradient_bands([0,10,10,0],20,2)
        self.assertEqual(bands[0],(0,20,0,10.0,10,0.0,10,20))
        self.assertEqual(bands[1],(0,20,0,15.0,10,10.0,10,20))
    def test_live_widgets_and_theme_switch(self):
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No display')
        try:
            root.geometry('1040x660')
            with patch('appearance.load_mode',return_value='dark'):appearance=Appearance(root)
            cards=PrestigeCards(root);cards.pack(fill='x')
            trend=PrestigeTrend(root,appearance);trend.pack(fill='x')
            app=Mock();app.session_clock=tk.StringVar(master=root,value='00:01:00')
            for key in ('start_btn','pause_btn','stop_btn','reset_btn'):
                setattr(app,key,ttk.Button(root,text=key,state='disabled' if key=='start_btn' else 'normal'))
            session=SessionPanel(root,app);session.pack(fill='x')
            recent=RecentLoot(root,Mock());recent.update_events([('t','item','You','Suede',2,0,'')])
            cards.update_metrics(60,100,200,2,sp=12,loot=2,types=1)
            self.assertEqual([v.get() for v in cards.values],['200','12','100','2'])
            from types import SimpleNamespace
            cards.reflow(SimpleNamespace(width=600));self.assertEqual(cards.cards[3].grid_info()['row'],1)
            cards.reflow(SimpleNamespace(width=300));self.assertEqual(cards.cards[3].grid_info()['row'],3)
            self.assertEqual(cards.cards[3].grid_info()['column'],0)
            cards.reflow(SimpleNamespace(width=900));self.assertEqual(cards.cards[3].grid_info()['column'],3)
            session.update_metrics(60,200,12,100,2,2,20,1)
            self.assertEqual(session.values['net'].get(),'4,800*')
            def descendants(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from descendants(child)
            self.assertFalse(any(isinstance(widget,ttk.Button) for widget in descendants(session)))
            self.assertTrue(app.start_btn.instate(['disabled']))
            app.pause_btn.configure(text='Resume')
            self.assertEqual(app.pause_btn.cget('text'),'Resume')
            self.assertEqual(session.values['xp'].get(),'200')
            self.assertFalse(session.detail_rows.winfo_manager())
            session.details_toggle.invoke()
            self.assertEqual(session.detail_rows.winfo_manager(),'pack')
            self.assertEqual(session.values['xp'].get(),'200')
            session.details_toggle.invoke()
            self.assertFalse(session.detail_rows.winfo_manager())
            trend.sample('a',1,1,True,2,3,4,5);trend.sample('a',31,10,True,20,30,40,50)
            self.assertEqual(len(trend.points[-1]),6)
            for i in range(5):trend.select(i)
            for theme in ('classic','prestige'):
                for mode in ('light','dark'):
                    appearance.apply(mode,theme);root.update_idletasks()
                    self.assertEqual(bool(cards.sigils[0].winfo_manager()),theme=='prestige')
                    self.assertEqual(cards.values[0].get(),'200')
            self.assertEqual(recent.rows[0][0].get(),'Suede')
        finally:root.destroy()

    def test_recent_loot_ignores_xp_only_updates_and_retries_failed_display(self):
        from types import SimpleNamespace
        panel=SimpleNamespace(last=None,rows=[(Mock(),Mock()) for _ in range(4)])
        events=[('t','item','You','Suede',2,0,'')]
        with patch('prestige_dashboard.set_text') as write:
            RecentLoot.update_events(panel,events)
            self.assertEqual(write.call_count,8)
            events.append(('t','xp','You','XP / SP',100,5,''))
            RecentLoot.update_events(panel,events)
            self.assertEqual(write.call_count,8)
            # In-place correction of a quantity invalidates the visible rows.
            events[0]=('t','item','You','Suede',3,0,'')
            previous=panel.last
            write.side_effect=RuntimeError('display temporarily unavailable')
            with self.assertRaises(RuntimeError):RecentLoot.update_events(panel,events)
            self.assertEqual(panel.last,previous)
            self.assertEqual(panel.last_rows,(('Suede',2),))
            write.side_effect=None
            write.reset_mock()
            RecentLoot.update_events(panel,events)
            self.assertEqual(write.call_count,8)
            self.assertEqual(panel.last_rows,(('Suede',3),))
            RecentLoot.update_events(panel,[])
            self.assertEqual(panel.last_rows,())
            self.assertEqual(write.call_count,16)

    def test_metric_snapshots_skip_idle_work_and_preserve_live_rates(self):
        from types import SimpleNamespace
        from history import rate
        cards=SimpleNamespace(values=[Mock() for _ in range(4)],totals=[Mock() for _ in range(4)])
        panel=SimpleNamespace(values={k:Mock() for k in ('xp','sp','adena','loot','xp_rate','sp_rate','adena_rate','net','kills')})
        def update(seconds,loot=2):
            PrestigeCards.update_metrics(cards,seconds,100,200,2,sp=12,loot=loot,types=1)
            SessionPanel.update_metrics(panel,seconds,200,12,100,loot,2,20,1)
        with patch('prestige_dashboard.rate',wraps=rate) as fmt,patch('prestige_dashboard.set_text') as write:
            update(60)
            self.assertEqual(fmt.call_count,8)
            self.assertEqual(write.call_count,17)
            for _ in range(10):update(60)
            self.assertEqual(fmt.call_count,8)
            self.assertEqual(write.call_count,17)
            update(61)
            self.assertEqual(fmt.call_count,16)
            self.assertEqual(write.call_count,25)
            update(61,loot=3)
            self.assertEqual(fmt.call_count,16)
            self.assertEqual(write.call_count,34)
            # A partial rendering failure must not suppress a retry.
            old=cards._rates_key
            write.side_effect=RuntimeError('temporary UI fault')
            with self.assertRaises(RuntimeError):update(62,loot=3)
            self.assertEqual(cards._rates_key,old)
            write.side_effect=None
            update(62,loot=3)
            self.assertNotEqual(cards._rates_key,old)
            update(0,loot=0)
            self.assertEqual(cards._rates_key[0][0][1],0)

    def test_metric_keys_distinguish_decimal_formatting_context(self):
        from decimal import Decimal,localcontext
        from prestige_dashboard import metric_key
        self.assertNotEqual(metric_key(Decimal('1.0')),metric_key(Decimal('1.00')))
        self.assertNotEqual(metric_key(1),metric_key(1.0))
        default=metric_key(Decimal('1.00'))
        with localcontext() as ctx:
            ctx.prec=8
            self.assertNotEqual(default,metric_key(Decimal('1.00')))

    def test_header_tracks_selected_theme_without_changing_release_identity(self):
        from types import SimpleNamespace
        from tracker import App
        from version import VERSION,BUILD_CHANNEL
        root=tk.Tcl()
        app=App.__new__(App)
        app.root=root
        app.header_status=tk.StringVar(master=root,value=App.header_text('prestige'))
        app.desktop_theme=tk.StringVar(master=root,value='Classic')
        app.dark_mode=tk.BooleanVar(master=root,value=True)
        app.appearance=SimpleNamespace(theme='prestige')
        def apply(mode,theme):
            app.appearance.theme=theme
        app.appearance.apply=apply
        with patch('tracker.save_appearance') as save:
            app.toggle_appearance()
            self.assertEqual(app.header_status.get(),f'CLASSIC  /  v{VERSION}  /  {BUILD_CHANNEL.upper()}')
            save.assert_called_once_with('dark','classic')
            app.desktop_theme.set('Prestige')
            app.dark_mode.set(False)
            app.toggle_appearance()
            self.assertEqual(app.header_status.get(),f'PRESTIGE  /  v{VERSION}  /  {BUILD_CHANNEL.upper()}')
            save.assert_called_with('light','prestige')

    def test_sidebar_collapse_preserves_navigation_and_review_count(self):
        from tracker import App
        from types import SimpleNamespace
        app=App.__new__(App)
        app.sidebar_collapsed=False
        app.nav_icons={'dashboard':'▦','review':'☷'}
        app.nav_labels={'dashboard':'Dashboard','review':'Reviews (3)'}
        app.reviews=SimpleNamespace(pending={i:None for i in range(3)})
        app.nav_buttons={k:Mock() for k in app.nav_labels}
        for name in ('sidebar_toggle','sidebar_search','sidebar_brand','sidebar_caption','sidebar_local','sidebar_state','sidebar_ornament'):
            setattr(app,name,Mock())
        with patch('tracker.write_preference') as save:
            app.apply_sidebar_layout()
            self.assertEqual(app.nav_buttons['dashboard'].configure.call_args.kwargs['text'],'▦   Overview')
            app.toggle_sidebar()
            self.assertTrue(app.sidebar_collapsed)
            self.assertEqual(app.nav_buttons['review'].configure.call_args.kwargs['text'],'☷  3')
            self.assertEqual(app.nav_buttons['dashboard'].configure.call_args.kwargs['style'],'Rail.TButton')
            save.assert_called_with('sidebar_collapsed',True)
            app.reviews.pending=dict.fromkeys(range(120))
            self.assertEqual(app.nav_caption('review'),'☷  99+')
            app.toggle_sidebar()
            self.assertFalse(app.sidebar_collapsed)
            self.assertEqual(app.nav_buttons['review'].configure.call_args.kwargs['text'],'☷   Activity  99+')
            save.assert_called_with('sidebar_collapsed',False)

    def test_chart_axis_labels_are_compact_but_preserve_scale(self):
        from appearance import axis_rate,axis_time
        self.assertEqual(axis_rate(0),'0')
        self.assertEqual(axis_rate(850),'850')
        self.assertEqual(axis_rate(56532),'56.53K')
        self.assertEqual(axis_rate(1500000),'1.5M')
        self.assertEqual(axis_rate(1e9),'1B')
        self.assertEqual(axis_time(30),'0.5m')
        self.assertEqual(axis_time(3900),'1h 05m')

    def test_dashboard_pairs_stack_only_on_narrow_widths(self):
        from tracker import App
        container,first,second=Mock(),Mock(),Mock()
        container._stacked_cards=None
        App.reflow_card_pair(container,first,second,460)
        self.assertTrue(container._stacked_cards)
        self.assertEqual(second.grid_configure.call_args.kwargs['row'],1)
        self.assertEqual(second.grid_configure.call_args.kwargs['column'],0)
        App.reflow_card_pair(container,first,second,470)
        second.grid_configure.assert_called_once()
        App.reflow_card_pair(container,first,second,600)
        self.assertFalse(container._stacked_cards)
        self.assertEqual(second.grid_configure.call_args.kwargs['row'],0)
        self.assertEqual(second.grid_configure.call_args.kwargs['column'],1)
        self.assertEqual(second.grid_configure.call_args.kwargs['pady'],0)

    def test_scroll_page_disables_bar_without_removing_layout_space(self):
        from scroll_ui import ScrollPage
        from types import SimpleNamespace
        bar=Mock()
        bar.instate.return_value=False
        page=SimpleNamespace(bar=bar)
        ScrollPage.scroll_changed(page,'0','1')
        bar.set.assert_called_with('0','1')
        bar.state.assert_called_with(['disabled'])
        ScrollPage.scroll_changed(page,'0.1','0.8')
        bar.state.assert_called_with(['!disabled'])
        bar.pack_forget.assert_not_called()

    def test_page_wheel_ignores_zero_delta_and_scroll_boundaries(self):
        from scroll_ui import ScrollPage
        from types import SimpleNamespace
        page=ScrollPage.__new__(ScrollPage)
        page.canvas=Mock()
        page.canvas.yview.return_value=(0,1)
        def wheel(delta,num=0):
            return ScrollPage.dispatch_wheel(SimpleNamespace(widget=page,delta=delta,num=num))
        self.assertIsNone(wheel(0))
        self.assertIsNone(wheel(120))
        self.assertIsNone(wheel(-120))
        page.canvas.yview_scroll.assert_not_called()
        page.canvas.yview.return_value=(.1,.8)
        self.assertEqual(wheel(120),'break')
        page.canvas.yview_scroll.assert_called_with(-3,'units')
        self.assertEqual(wheel(0,5),'break')
        page.canvas.yview_scroll.assert_called_with(3,'units')

    def test_command_search_covers_every_settings_section_and_accepts_word_order(self):
        from tracker import App
        app=App.__new__(App)
        app.nav_labels={'dashboard':'Dashboard','review':'Reviews (0)'}
        app.settings_scroll=dict.fromkeys(('Tracking','HUD','Player status','Appearance','Updates','Recognition','Advanced'))
        app.sidebar_collapsed=False
        app.navigate=Mock();app.open_settings_section=Mock()
        app.open_monster_reviews=Mock();app.toggle_sidebar=Mock()
        commands=app.navigation_commands()
        by_label=dict(commands)
        for section in app.settings_scroll:
            by_label[section+' settings']()
            app.open_settings_section.assert_called_with(section)
        by_label['Dashboard']()
        app.navigate.assert_called_with('dashboard')
        by_label['Monster reviews']()
        app.open_monster_reviews.assert_called_once()
        self.assertIn('Collapse sidebar',by_label)
        self.assertEqual([label for label,_ in app.matching_commands(commands,'  settings appearance ')],['Appearance settings'])
        self.assertEqual(app.matching_commands(commands,'not-a-command'),[])
        app.sidebar_collapsed=True
        self.assertIn('Expand sidebar',dict(app.navigation_commands()))

    def test_recent_loot_repairs_partial_redraw_on_reverted_source(self):
        from types import SimpleNamespace
        panel=SimpleNamespace(rows=[(Mock(),Mock()) for _ in range(4)],last=None)
        old=[('t','item','You','Suede',2,0,'old')]
        new=[('t','item','You','Thread',3,0,'new')]
        with patch('prestige_dashboard.set_text') as write:
            RecentLoot.update_events(panel,old)
            # First label write succeeds, the second fails. The original
            # source returns before the next tick; both labels must repair.
            write.side_effect=[None,RuntimeError('partial UI write')]
            with self.assertRaises(RuntimeError):RecentLoot.update_events(panel,new)
            self.assertTrue(panel._redraw_pending)
            write.side_effect=None;write.reset_mock()
            RecentLoot.update_events(panel,old)
            self.assertEqual(write.call_count,8)
            self.assertEqual(panel.last_rows,(('Suede',2),))
            self.assertFalse(panel._redraw_pending)
            write.reset_mock()
            RecentLoot.update_events(panel,old)
            write.assert_not_called()

    def test_dashboard_metric_recovery_after_partial_write_and_reversion(self):
        from types import SimpleNamespace
        for panel,update,totals_count,rates_count in (
            (SimpleNamespace(values=[Mock() for _ in range(4)],totals=[Mock() for _ in range(4)]),
             lambda p,s,x:PrestigeCards.update_metrics(p,s,100,x,2,sp=12,loot=2,types=1),5,3),
            (SimpleNamespace(values={k:Mock() for k in ('xp','sp','adena','loot','xp_rate','sp_rate','adena_rate','net','kills')}),
             lambda p,s,x:SessionPanel.update_metrics(p,s,x,12,100,2,2,20,1),4,5)):
            with patch('prestige_dashboard.set_text') as write:
                update(panel,60,200)
                old=panel._totals_key
                write.side_effect=[None,RuntimeError('partial totals write')]
                with self.assertRaises(RuntimeError):update(panel,60,300)
                self.assertEqual(panel._totals_key,old)
                write.side_effect=None;write.reset_mock()
                update(panel,60,200)
                self.assertEqual(write.call_count,totals_count)
                self.assertFalse(panel._totals_pending)
                write.side_effect=[None,RuntimeError('partial rates write')]
                old=panel._rates_key
                with self.assertRaises(RuntimeError):update(panel,61,200)
                self.assertEqual(panel._rates_key,old)
                write.side_effect=None;write.reset_mock()
                update(panel,60,200)
                self.assertEqual(write.call_count,rates_count)
                self.assertFalse(panel._rates_pending)
                write.reset_mock()
                update(panel,60,200)
                write.assert_not_called()
