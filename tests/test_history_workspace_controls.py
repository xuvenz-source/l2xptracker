import unittest
from unittest.mock import Mock
from history_ui import history_action_states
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
