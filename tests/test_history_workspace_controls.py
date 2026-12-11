import unittest
from unittest.mock import Mock
from history_ui import HistoryWindow,history_action_states,history_sash_position
from inventory_tiles import inventory_columns,LootTileGrid


class HistoryActionTests(unittest.TestCase):
    def test_no_selection_keeps_organisation_available(self):
        state=history_action_states(())
        self.assertTrue(state['new_section'] and state['new_folder'] and state['destination'])
        self.assertFalse(any(state[k] for k in ('move','rename','delete','merge','review','costs','export')))

    def test_single_original_versus_merged_or_folder(self):
        for kind,editable,exportable in (('original',True,True),('merged',False,True),('folder',False,False)):
            state=history_action_states([kind])
            self.assertTrue(state['move'] and state['rename'] and state['delete'])
            self.assertEqual(state['review'],editable)
            self.assertEqual(state['costs'],editable)
            self.assertEqual(state['export'],exportable)
            self.assertFalse(state['merge'])

    def test_multiselection_merge_requires_only_reports(self):
        self.assertTrue(history_action_states(['original','merged'])['merge'])
        self.assertFalse(history_action_states(['original','folder'])['merge'])
        self.assertFalse(history_action_states(['original','merged'])['export'])


class HistoryPaneTests(unittest.TestCase):
    def test_sash_reserves_session_rows_at_small_heights(self):
        self.assertIsNone(history_sash_position(1,.60,29))
        self.assertEqual(history_sash_position(400,.60,29),240)
        self.assertEqual(history_sash_position(220,.05,29),137)
        self.assertEqual(history_sash_position(200,.60,34),135)
        self.assertEqual(history_sash_position(400,.95,29),290)
        self.assertGreater(history_sash_position(80,.60,34),0)

    def test_mapped_session_tree_remains_visible_and_expand_restores_details(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        import tkinter as tk
        from tkinter import ttk
        from appearance import Appearance
        from history import Archive
        from test_v016 import data
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No desktop display')
        try:
            root.geometry('1080x620')
            appearance=Appearance(root)
            appearance.apply('dark','classic')
            parent=ttk.Frame(root);parent.pack(fill='both',expand=True)
            with tempfile.TemporaryDirectory() as folder:
                archive=Archive(Path(folder)/'sessions.sqlite3')
                for i in range(8):archive.save(str(i),f'Session {i}',data(100,20,30))
                page=HistoryWindow(SimpleNamespace(root=root,archive=archive,
                    appearance=appearance,section_frames={}),parent=parent)
                root.update()
                row=page.tree.get_children()[0]
                page.tree.selection_set(row);page.tree.focus(row);root.update()
                for width,height,theme in ((1080,620,'classic'),(840,440,'classic'),
                                           (1080,620,'prestige')):
                    appearance.apply('dark',theme)
                    root.geometry(f'{width}x{height}');root.update()
                    position=page.split.sashpos(0)
                    expected=history_sash_position(page.split.winfo_height(),page.split_fraction,
                        int(ttk.Style(root).lookup('Treeview','rowheight')))
                    self.assertGreaterEqual(position,expected-8)
                    x,y,w,h=page.tree.bbox(row)
                    self.assertGreater(h,0)
                    self.assertLessEqual(y+h,page.tree.winfo_height())
                page.detail_tabs.select(page.inventory);root.update()
                before=page.tree.winfo_height()
                page.expand_sessions_button.invoke();root.update()
                self.assertEqual(len(page.split.panes()),1)
                self.assertGreater(page.tree.winfo_height(),before)
                self.assertEqual(page.tree.selection(),(row,))
                page.expand_sessions_button.invoke();root.update()
                self.assertEqual(len(page.split.panes()),2)
                self.assertEqual(page.detail_tabs.select(),str(page.inventory))
                self.assertEqual(page.tree.selection(),(row,))
        finally:root.destroy()

    def test_expand_and_restore_preserves_pane_and_fraction(self):
        page=HistoryWindow.__new__(HistoryWindow)
        page.session_list_expanded=False;page.sash_dragging=False;page.split_fraction=.65
        page.split=Mock();page.detail_pane=Mock();page.expand_sessions_button=Mock()
        page.schedule_split_layout=Mock()
        page.toggle_session_list()
        self.assertTrue(page.session_list_expanded)
        page.split.forget.assert_called_once_with(page.detail_pane)
        page.expand_sessions_button.configure.assert_called_with(text='Show session details')
        page.toggle_session_list()
        self.assertFalse(page.session_list_expanded)
        page.split.add.assert_called_once_with(page.detail_pane,weight=2)
        self.assertEqual(page.split_fraction,.65)
        page.schedule_split_layout.assert_called_once_with()


class HistorySummaryTests(unittest.TestCase):
    def test_unchanged_summary_keeps_scroll_and_selection(self):
        page=HistoryWindow.__new__(HistoryWindow)
        page.summary_text=Mock();page.details=Mock(get=Mock(return_value='Same'))
        page.summary_rendered='Same';page.schedule_summary_sync=Mock()
        page.show_summary()
        page.summary_text.delete.assert_not_called()
        page.summary_text.yview_moveto.assert_not_called()
        page.schedule_summary_sync.assert_not_called()
        page.details.get.return_value='New'
        page.show_summary()
        page.summary_text.insert.assert_called_once_with('1.0','New')
        page.summary_text.yview_moveto.assert_called_once_with(0)
        self.assertEqual(page.summary_rendered,'New')

    def test_failed_summary_write_restores_read_only_state_and_retries(self):
        page=HistoryWindow.__new__(HistoryWindow)
        page.summary_text=Mock();page.details=Mock(get=Mock(return_value='New'))
        page.summary_rendered='Old';page.schedule_summary_sync=Mock()
        page.summary_text.insert.side_effect=RuntimeError('write failed')
        with self.assertRaises(RuntimeError):page.show_summary()
        page.summary_text.configure.assert_called_with(state='disabled')
        self.assertIsNone(page.summary_rendered)
        page.summary_text.insert.side_effect=None
        page.show_summary()
        self.assertEqual(page.summary_rendered,'New')

    def test_destroy_cancels_summary_job_and_trace_once(self):
        page=HistoryWindow.__new__(HistoryWindow)
        page.win=Mock();page.summary_text=Mock();page.details=Mock()
        page.summary_sync_job='job';page.summary_trace='trace'
        page.cleanup_summary(Mock(widget=Mock()))
        page.summary_text.after_cancel.assert_not_called()
        page.cleanup_summary(Mock(widget=page.win))
        page.cleanup_summary(Mock(widget=page.win))
        page.summary_text.after_cancel.assert_called_once_with('job')
        page.details.trace_remove.assert_called_once_with('write','trace')
        self.assertIsNone(page.summary_sync_job)
        self.assertIsNone(page.summary_trace)


class InventoryReflowTests(unittest.TestCase):
    def test_responsive_columns_are_bounded(self):
        for compact,limit in ((True,10),(False,4)):
            self.assertEqual(inventory_columns(1,compact,limit),1)
            self.assertEqual(inventory_columns(10000,compact,limit),limit)
        self.assertEqual(inventory_columns(220,True,10),5)
        self.assertEqual(inventory_columns(300,False,4),2)

    def test_reflow_moves_existing_tiles_without_recreating_them(self):
        grid=LootTileGrid.__new__(LootTileGrid)
        grid.columns=6;grid.compact=True;grid.drawn=True
        grid.tiles=(('Ore',2),('Bone',3),('Thread',4))
        grid.tooltip=Mock();grid.columnconfigure=Mock()
        children=[Mock() for _ in grid.tiles]
        grid.winfo_children=Mock(return_value=children)
        grid.photos=[object()];photos=grid.photos
        self.assertTrue(grid.reflow(90,6))
        self.assertEqual(grid.columns,2)
        children[2].grid_configure.assert_called_once_with(row=1,column=0)
        self.assertIs(grid.photos,photos)
        self.assertTrue(grid.drawn)
        for child in children:child.destroy.assert_not_called()
        self.assertFalse(grid.reflow(92,6))
        grid.winfo_children.assert_called_once()

    def test_empty_grid_and_undrawn_state(self):
        grid=LootTileGrid.__new__(LootTileGrid)
        grid.columns=6;grid.compact=True;grid.drawn=True;grid.tiles=()
        grid.tooltip=Mock();grid.columnconfigure=Mock();label=Mock()
        grid.winfo_children=Mock(return_value=[label])
        self.assertTrue(grid.reflow(90,6))
        label.grid_configure.assert_called_once_with(columnspan=2)
        grid.drawn=False
        self.assertTrue(grid.reflow(132,6))
        grid.winfo_children.assert_called_once()


if __name__=='__main__':unittest.main()
