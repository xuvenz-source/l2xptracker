import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import Mock
from monster_ui import MonsterLibraryWindow


class MonsterLibraryLayoutTests(unittest.TestCase):
    def setUp(self):
        try:self.root=tk.Tk()
        except tk.TclError:self.skipTest('Tk display unavailable')
        self.addCleanup(self.root.destroy)
        self.app=Mock()
        self.app.root=self.root
        self.app.monster_level.return_value=20
        profiles={key:dict(id=key,name=name,level=level,xp=xp,sp=sp,
                          drop=dict(monster=f'{name} Lv.{level}',selected=[],rows=[]))
                  for key,name,level,xp,sp in [('pincher','Pincher',16,471,19),('eye','Monster Eye Searcher',22,1258,60)]}
        self.app.monster_library=dict(profiles=profiles,active=['pincher','eye'],
                                      default='pincher',full_solo=False,learned=[])
        def persist(lib):self.app.monster_library=lib
        self.app.set_monster_library.side_effect=persist
        self.page=ttk.Frame(self.root)
        self.page.pack(fill='both',expand=True)

    def test_compact_page_actions_and_default_remain_accessible(self):
        self.root.geometry('650x420')
        library=MonsterLibraryWindow(self.app,self.page)
        self.root.update()
        for widget in (library.apply_button,library.default_choice,library.tree):
            self.assertTrue(widget.winfo_ismapped())
            self.assertGreater(widget.winfo_height(),5)
            self.assertLessEqual(widget.winfo_rooty()+widget.winfo_height(),
                                 self.page.winfo_rooty()+self.page.winfo_height())
        library.default_choice.current(library.default_ids.index('eye'))
        library.tree.selection_set('pincher')
        library.change_active(False)
        library.tree.selection_set('eye')
        library.apply_button.invoke()
        self.app.set_monster_library.assert_called_once()
        self.assertEqual(self.app.monster_library['active'],['eye'])
        self.assertEqual(self.app.monster_library['default'],'eye')
        self.assertIn('Changes applied',library.status.get())
        self.assertEqual(library.tree.item('eye','values')[-1],'Default')
        self.assertEqual(library.tree.item('pincher','values')[-1],'Saved')

    def test_roster_actions_follow_current_selection(self):
        self.root.geometry('880x650')
        library=MonsterLibraryWindow(self.app,self.page)
        library.show_profile()
        self.assertEqual(str(library.edit_button.cget('state')),'disabled')
        self.assertEqual(library.roster_menu.entrycget(0,'state'),'disabled')
        library.tree.selection_set('eye');library.show_profile()
        self.assertEqual(str(library.edit_button.cget('state')),'normal')
        self.assertEqual(library.roster_menu.entrycget(0,'state'),'normal')
        library.tree.selection_set('pincher','eye');library.show_profile()
        self.assertEqual(str(library.edit_button.cget('state')),'disabled')
        self.assertEqual(library.roster_menu.entrycget(1,'state'),'normal')
        self.app.set_monster_library.assert_not_called()

    def test_default_is_included_in_active_roster(self):
        self.root.geometry('880x650')
        library=MonsterLibraryWindow(self.app,self.page)
        self.root.update()
        library.tree.selection_set('eye')
        library.default_choice.current(library.default_ids.index('pincher'))
        library.apply_button.invoke()
        self.assertEqual(set(self.app.monster_library['active']),{'pincher','eye'})
        self.assertEqual(self.app.monster_library['default'],'pincher')
        library.default_choice.current(0)
        library.tree.selection_set('pincher')
        library.change_active(False)
        library.tree.selection_set('eye')
        library.apply_button.invoke()
        self.assertEqual(self.app.monster_library['active'],['eye'])
        self.assertIsNone(self.app.monster_library['default'])

    def test_search_and_inspection_do_not_change_saved_roster(self):
        library=MonsterLibraryWindow(self.app,self.page)
        library.tree.selection_set('eye')
        library.search.set('pincher')
        self.assertEqual(library.tree.get_children(),('pincher',))
        self.assertEqual(library.draft_active,['pincher','eye'])
        library.apply()
        self.assertEqual(self.app.monster_library['active'],['pincher','eye'])
        self.app.set_monster_library.assert_not_called()
        library.search.set('')
        library.tree.selection_set('eye')
        library.change_active(False)
        self.assertTrue(library.dirty())
        library.search.set('pincher')
        library.apply()
        self.assertEqual(self.app.monster_library['active'],['pincher'])
        self.assertEqual(self.app.monster_library['default'],'pincher')

    def test_reconfirm_retains_only_unique_unchanged_drop_targets(self):
        from drop_ui import retained_targets
        a=dict(name='Iron Ore',group='50',chance='10',group_id=1)
        b=dict(name='Coal',group='50',chance='20',group_id=1)
        changed=dict(b,chance='21')
        self.assertEqual(retained_targets([a,b],[0,1],[b,a]),[0,1])
        self.assertEqual(retained_targets([a,b],[0],[b,a]),[1])
        self.assertEqual(retained_targets([a,b],[0,1],[changed,a]),[1])
        self.assertEqual(retained_targets([a,b],[0],[a,a,b]),[])
        self.assertEqual(retained_targets([a,a],[0],[a]),[])

    def test_editing_saved_inactive_profile_does_not_activate_it(self):
        from tracker import App
        from copy import deepcopy
        app=App.__new__(App)
        app.monster_library=deepcopy(self.app.monster_library)
        app.monster_library['active']=['pincher']
        def persist(lib):app.monster_library=lib
        app.set_monster_library=Mock(side_effect=persist)
        original=deepcopy(app.monster_library['profiles']['eye'])
        app.save_monster_profile(original)
        app.set_monster_library.assert_not_called()
        app.save_monster_profile(dict(original,xp=1300))
        self.assertEqual(app.monster_library['active'],['pincher'])
        self.assertEqual(app.monster_library['profiles']['eye']['xp'],1300)
        app.save_monster_profile(dict(original,id='new'))
        self.assertEqual(app.monster_library['active'],['pincher','new'])
        self.assertEqual(app.monster_library['default'],'pincher')
