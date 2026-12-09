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

    def test_managed_snapshot_preserves_native_selection_and_reconciles_changed_rows(self):
        from table_updates import OwnedTableSnapshot
        cache=OwnedTableSnapshot()
        rows=[(('reward','Ore'),('Ore','5')),(('reward','Adena'),('Adena','333'))]
        cache.sync(self.tree,rows)
        ore,adena=self.tree.get_children()
        self.tree.selection_set(ore);self.tree.focus(ore)
        with patch.object(self.tree,'get_children',wraps=self.tree.get_children) as children,patch.object(self.tree,'item',wraps=self.tree.item) as item:
            cache.sync(self.tree,rows)
            children.assert_not_called();item.assert_not_called()
            cache.sync(self.tree,[rows[0],(rows[1][0],('Adena','334'))])
            children.assert_called_once()
            self.assertEqual(str(self.tree.item(adena,'values')[1]),'334')
        self.assertEqual(self.tree.selection(),(ore,))
        self.assertEqual(self.tree.focus(),ore)
        cache.invalidate()
        self.tree.delete(*self.tree.get_children())
        cache.sync(self.tree,rows)
        self.assertEqual(self.tree.get_children(),(ore,adena))

    def test_duplicate_keys_leave_existing_tree_unchanged(self):
        ids=sync_rows(self.tree,[('first',('A','1')),('second',('B','2'))])
        self.tree.selection_set(ids[1])
        with self.assertRaises(ValueError):
            sync_rows(self.tree,[('new',('C','3')),('new',('D','4'))])
        self.assertEqual(self.tree.get_children(),tuple(ids))
        self.assertEqual(self.tree.selection(),(ids[1],))


class OwnedTableSnapshotTests(unittest.TestCase):
    def test_unchanged_rows_skip_native_calls_and_mutations_reconcile(self):
        from table_updates import OwnedTableSnapshot
        from unittest.mock import Mock
        cache=OwnedTableSnapshot();tree=Mock();writer=Mock()
        rows=[(('cost','shot'),['Shot','5'])]
        cache.sync(tree,rows,writer=writer)
        for _ in range(20):cache.sync(tree,rows,writer=writer)
        writer.assert_called_once_with(tree,((('cost','shot'),('Shot','5')),))
        rows[0][1][1]='6'
        cache.sync(tree,rows,writer=writer)
        self.assertEqual(writer.call_count,2)
        self.assertEqual(cache.rows,((('cost','shot'),('Shot','6')),))
        cache.sync(Mock(),rows,writer=writer)
        self.assertEqual(writer.call_count,3)

    def test_failed_sync_and_reversion_do_not_skip_repair(self):
        from table_updates import OwnedTableSnapshot
        from unittest.mock import Mock
        cache=OwnedTableSnapshot();tree=Mock();writer=Mock()
        old=[('one',('A','1'))];new=[('one',('A','2'))]
        cache.sync(tree,old,writer=writer)
        writer.side_effect=RuntimeError('partial native update')
        with self.assertRaises(RuntimeError):cache.sync(tree,new,writer=writer)
        self.assertIsNone(cache.rows)
        writer.side_effect=None
        cache.sync(tree,old,writer=writer)
        self.assertEqual(writer.call_count,3)
        self.assertEqual(cache.rows,tuple(old))

    def test_bound_and_explicit_clear(self):
        from table_updates import OwnedTableSnapshot
        from unittest.mock import Mock
        cache=OwnedTableSnapshot();tree=Mock();writer=Mock()
        rows=[(('reward',str(i)),(str(i),'1')) for i in range(cache.LIMIT+1)]
        cache.sync(tree,rows,writer=writer)
        cache.sync(tree,rows,writer=writer)
        self.assertIsNone(cache.rows)
        self.assertEqual(writer.call_count,2)
        cache.sync(tree,[],writer=writer)
        cache.sync(tree,[],writer=writer)
        self.assertEqual(writer.call_count,3)
        cache.invalidate()
        cache.sync(tree,[],writer=writer)
        self.assertEqual(writer.call_count,4)

    def test_duplicate_rows_are_not_committed(self):
        from table_updates import OwnedTableSnapshot
        from unittest.mock import Mock
        cache=OwnedTableSnapshot();tree=Mock()
        with self.assertRaises(ValueError):
            cache.sync(tree,[('same',('A','1')),('same',('B','2'))])
        tree.get_children.assert_not_called()
        self.assertIsNone(cache.rows)
