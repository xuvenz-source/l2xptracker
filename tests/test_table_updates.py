import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch
from table_updates import sync_rows, row_id


class TableUpdateTests(unittest.TestCase):
    def setUp(self):
        try:self.root=tk.Tk()
        except tk.TclError:self.skipTest('Tk display unavailable')
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        self.tree=ttk.Treeview(self.root,columns=('a','b'),show='headings')

    def test_update_preserves_selection_focus_and_existing_rows(self):
        rows=[(('reward','You','Ore'),('Ore','2')),
              (('reward','You','Adena'),('Adena','500'))]
        ore,adena=sync_rows(self.tree,rows)
        self.tree.selection_set(ore)
        self.tree.focus(ore)
        with patch.object(self.tree,'insert',wraps=self.tree.insert) as insert,patch.object(self.tree,'delete',wraps=self.tree.delete) as delete,patch.object(self.tree,'move',wraps=self.tree.move) as move:
            sync_rows(self.tree,[(rows[0][0],('Ore','3')),rows[1]])
            insert.assert_not_called()
            delete.assert_not_called()
            move.assert_not_called()
        self.assertEqual(str(self.tree.item(ore,'values')[1]),'3')
        self.assertEqual(self.tree.selection(),(ore,))
        self.assertEqual(self.tree.focus(),ore)

    def test_unchanged_rows_have_no_widget_mutations(self):
        rows=[(('cost','shot'),('Shot','5'))]
        sync_rows(self.tree,rows)
        with patch.object(self.tree,'item',wraps=self.tree.item) as item,patch.object(self.tree,'insert',wraps=self.tree.insert) as insert,patch.object(self.tree,'delete',wraps=self.tree.delete) as delete,patch.object(self.tree,'move',wraps=self.tree.move) as move:
            sync_rows(self.tree,rows)
            insert.assert_not_called()
            delete.assert_not_called()
            move.assert_not_called()
            self.assertFalse(any(call.kwargs for call in item.call_args_list))

    def test_insert_remove_reorder_and_reset(self):
        rows=[(('reward','A'),('A','1')),(('reward','B'),('B','2'))]
        a,b=sync_rows(self.tree,rows)
        c=row_id(('reward','C'))
        self.assertEqual(sync_rows(self.tree,[(('reward','C'),('C','3')),rows[1],rows[0]]),[c,b,a])
        self.assertEqual(self.tree.get_children(),(c,b,a))
        sync_rows(self.tree,[rows[1]])
        self.assertEqual(self.tree.get_children(),(b,))
        sync_rows(self.tree,[])
        self.assertEqual(self.tree.get_children(),())
        self.assertEqual(sync_rows(self.tree,rows),[a,b])

    def test_estimates_and_actual_rewards_do_not_share_identity(self):
        key=('You','Adena')
        a,b=sync_rows(self.tree,[(('reward',*key),('Adena','10')),(('estimate',*key),('Adena','20'))])
        self.assertNotEqual(a,b)
        with self.assertRaises(ValueError):
            sync_rows(self.tree,[(key,('a','1')),(key,('b','2'))])
        self.assertEqual(self.tree.get_children(),(a,b))

    def test_large_reorder_uses_one_tcl_call_and_retains_selected_items(self):
        rows=[(('reward',str(i)),(str(i),'1')) for i in range(200)]
        ids=sync_rows(self.tree,rows)
        self.tree.selection_set(ids[20],ids[100])
        self.tree.focus(ids[100])
        with patch.object(self.tree,'set_children',wraps=self.tree.set_children) as order,patch.object(self.tree,'move',wraps=self.tree.move) as move,patch.object(self.tree,'insert',wraps=self.tree.insert) as insert,patch.object(self.tree,'delete',wraps=self.tree.delete) as delete:
            sync_rows(self.tree,rows[::-1])
            order.assert_called_once_with('',*ids[::-1])
            move.assert_not_called();insert.assert_not_called();delete.assert_not_called()
            sync_rows(self.tree,rows[::-1])
            order.assert_called_once()
        self.assertEqual(self.tree.get_children(),tuple(ids[::-1]))
        self.assertEqual(set(self.tree.selection()),{ids[20],ids[100]})
        self.assertEqual(self.tree.focus(),ids[100])

    def test_duplicate_keys_leave_existing_tree_unchanged(self):
        ids=sync_rows(self.tree,[('first',('A','1')),('second',('B','2'))])
        self.tree.selection_set(ids[1])
        with self.assertRaises(ValueError):
            sync_rows(self.tree,[('new',('C','3')),('new',('D','4'))])
        self.assertEqual(self.tree.get_children(),tuple(ids))
        self.assertEqual(self.tree.selection(),(ids[1],))
