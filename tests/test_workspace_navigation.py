import unittest
from workspace_navigation import (SECTIONS,PAGE_GROUP,SECTION_PAGES,SETTINGS_GROUPS,
                                  group_for,primary_caption,child_caption)


class WorkspaceNavigationTests(unittest.TestCase):
    def test_five_groups_cover_every_existing_page_once(self):
        self.assertEqual(len(SECTIONS),5)
        pages=[key for _,_,_,items in SECTIONS for key,_ in items]
        self.assertEqual(len(pages),len(set(pages)))
        self.assertEqual(set(pages),{'dashboard','progression','loot','history','monsters',
                                    'review','kill_review','activity','settings','party','target_history','item_library','price_library'})
        self.assertEqual(set(PAGE_GROUP),set(pages))
        self.assertEqual(group_for('kill_review'),'review')
        self.assertEqual(group_for('party'),'settings')
        self.assertEqual(group_for('target_history'),'history')
        self.assertEqual(group_for('item_library'),'monsters')
        self.assertEqual(group_for('price_library'),'monsters')
        self.assertIsNone(group_for('unknown'))

    def test_primary_default_and_secondary_lookup(self):
        for group,_,_,pages in SECTIONS:
            self.assertEqual(SECTION_PAGES[group],pages)
            self.assertEqual(pages[0][0],group)
            for page,_ in pages:self.assertEqual(group_for(page),group)

    def test_pending_review_badge_is_not_lost_when_collapsed(self):
        self.assertIn('Activity',primary_caption('review',False,12))
        self.assertIn('12',primary_caption('review',True,12))
        self.assertIn('99+',primary_caption('review',True,105))
        self.assertNotIn('0',primary_caption('review',False,0))
        self.assertNotIn('12',primary_caption('history',False,12))
        self.assertEqual(child_caption('review','OCR reviews',7),'OCR reviews (7)')

    def test_section_keyboard_shortcut_respects_busy_and_capture_selection(self):
        from tracker import App
        from unittest.mock import Mock
        app=App.__new__(App)
        app.navigate_section=Mock()
        app.update_busy=False;app.selecting=False
        self.assertEqual(app.section_shortcut('history'),'break')
        app.navigate_section.assert_called_once_with('history')
        app.update_busy=True
        app.section_shortcut('settings')
        app.update_busy=False;app.selecting=True
        app.section_shortcut('monsters')
        app.navigate_section.assert_called_once_with('history')

    def test_command_execution_rechecks_busy_state_after_palette_open(self):
        from tracker import App
        from unittest.mock import Mock
        app=App.__new__(App)
        window=Mock();command=Mock()
        app.update_busy=True;app.selecting=False
        self.assertFalse(app.run_navigation_command(window,command))
        app.update_busy=False;app.selecting=True
        self.assertFalse(app.run_navigation_command(window,command))
        window.destroy.assert_not_called();command.assert_not_called()
        app.selecting=False
        self.assertTrue(app.run_navigation_command(window,command))
        window.destroy.assert_called_once_with();command.assert_called_once_with()

    def test_command_shortcut_consumes_event_and_existing_window_is_reused(self):
        from tracker import App
        from unittest.mock import Mock
        app=App.__new__(App)
        app.update_busy=False;app.selecting=False
        app.command_window=Mock();app.command_window.winfo_exists.return_value=True
        app.command_entry=Mock()
        self.assertEqual(app.command_shortcut(),'break')
        app.command_window.deiconify.assert_called_once_with()
        app.command_window.lift.assert_called_once_with()
        app.command_entry.focus_set.assert_called_once_with()

    def test_command_dismiss_restores_only_visible_focus_when_safe(self):
        from tracker import App
        from unittest.mock import Mock
        app=App.__new__(App);app.update_busy=False;app.selecting=False
        window=Mock();prior=Mock()
        prior.winfo_exists.return_value=True;prior.winfo_viewable.return_value=True
        self.assertEqual(app.dismiss_command_search(window,prior),'break')
        window.destroy.assert_called_once_with();prior.focus_set.assert_called_once_with()
        prior.focus_set.reset_mock();prior.winfo_viewable.return_value=False
        app.dismiss_command_search(window,prior)
        prior.focus_set.assert_not_called()
        prior.winfo_viewable.return_value=True;app.selecting=True
        app.dismiss_command_search(window,prior)
        prior.focus_set.assert_not_called()
        app.selecting=False;app.update_busy=True
        app.dismiss_command_search(window,prior)
        prior.focus_set.assert_not_called()

    def test_command_search_matching_empty_and_multiword(self):
        from tracker import App
        from unittest.mock import Mock
        commands=[('Monster history',Mock()),('Session history',Mock()),('Monster library',Mock())]
        self.assertEqual(App.matching_commands(commands,'  HISTORY monster '),commands[:1])
        self.assertEqual(App.matching_commands(commands,'unmatched'),[])
        self.assertEqual(App.matching_commands(commands,'  '),commands)

    def test_command_search_indexes_visible_settings_captions(self):
        from tracker import App
        from unittest.mock import Mock
        app=App.__new__(App)
        app.nav_labels={'dashboard':'Dashboard'}
        app.settings_scroll=dict.fromkeys(key for _,entries in SETTINGS_GROUPS for key,_ in entries)
        app.sidebar_collapsed=False
        app.navigate=Mock();app.open_settings_section=Mock()
        app.open_monster_reviews=Mock();app.toggle_sidebar=Mock()
        commands=app.navigation_commands()
        self.assertEqual(len(commands),len(dict(commands)))
        for _,entries in SETTINGS_GROUPS:
            for key,caption in entries:
                dict(commands)[caption+' settings']()
                app.open_settings_section.assert_called_with(key)
        for query,expected in (('diagnostics','Diagnostics & data settings'),
                               ('health mana','Health & mana settings'),
                               ('theme','Theme settings')):
            self.assertIn(expected,[label for label,_ in app.matching_commands(commands,query)])

    def test_settings_index_switches_layout_without_recreating_pages(self):
        from tracker import App
        from unittest.mock import Mock
        app=App.__new__(App)
        app.settings_index=Mock(winfo_reqwidth=Mock(return_value=200))
        app.settings_compact_bar=Mock();app.settings_tabs=Mock()
        app.settings_compact=False;app.sync_settings_navigation=Mock()
        app.reflow_settings_index(1)
        app.reflow_settings_index(700)
        app.settings_index.pack_forget.assert_not_called()
        app.reflow_settings_index(600)
        self.assertTrue(app.settings_compact)
        app.settings_index.pack_forget.assert_called_once_with()
        app.settings_compact_bar.pack.assert_called_once_with(side='top',fill='x',before=app.settings_tabs,pady=(0,6))
        app.reflow_settings_index(590)
        app.settings_index.pack_forget.assert_called_once_with()
        app.reflow_settings_index(700)
        self.assertFalse(app.settings_compact)
        app.settings_compact_bar.pack_forget.assert_called_once_with()
        app.settings_index.pack.assert_called_once_with(side='left',fill='y',before=app.settings_tabs)
        app.settings_tabs.pack_forget.assert_not_called()
        app.settings_tabs.select.assert_not_called()
        self.assertEqual(app.sync_settings_navigation.call_count,2)

    def test_settings_picker_and_deep_link_respect_busy_state(self):
        from tracker import App
        from unittest.mock import Mock
        app=App.__new__(App)
        app.settings_scroll={'HUD':'hud-page','Advanced':'diagnostics-page'}
        app.settings_captions={'HUD':'Game HUD','Advanced':'Diagnostics & data'}
        app.settings_choice=Mock(get=Mock(return_value='Diagnostics & data'))
        app.settings_tabs=Mock();app.navigate=Mock();app.sync_settings_navigation=Mock()
        app.update_busy=False;app.selecting=True
        app.choose_settings_section()
        app.settings_tabs.select.assert_not_called()
        app.selecting=False;app.update_busy=True
        app.choose_settings_section()
        app.settings_tabs.select.assert_not_called()
        app.update_busy=False
        app.open_settings_section('missing')
        app.settings_tabs.select.assert_not_called()
        app.choose_settings_section()
        app.navigate.assert_called_once_with('settings')
        app.settings_tabs.select.assert_called_once_with('diagnostics-page')

    def test_settings_deep_link_keys_preserved(self):
        keys=[key for _,entries in SETTINGS_GROUPS for key,_ in entries]
        self.assertEqual(len(keys),len(set(keys)))
        self.assertEqual(set(keys),{'Tracking','Recognition','HUD','Player status','Appearance','Updates','Advanced'})


if __name__=='__main__':unittest.main()
