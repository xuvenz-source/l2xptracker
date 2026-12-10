import unittest
from unittest.mock import Mock
import tkinter as tk
from tkinter import ttk
from workspace_widgets import fit_columns,reflow_controls,PageHeader,wrapped_label


class WorkspaceWidgetTests(unittest.TestCase):
    def test_column_limits(self):
        for width,expected in ((0,1),(199,1),(400,2),(1000,3)):
            self.assertEqual(fit_columns(width,200,3),expected)

    def test_reflow_preserves_control_instances_and_footer(self):
        cells=[Mock() for _ in range(5)];footer=Mock()
        reflow_controls(cells,2,footer)
        cells[4].grid_configure.assert_called_once_with(row=2,column=0,sticky='w')
        footer.grid_configure.assert_called_once_with(row=3,column=0,columnspan=2)
        for cell in cells:cell.destroy.assert_not_called()

    def test_header_wraps_at_allocated_width_and_keeps_action(self):
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No desktop display')
        try:
            root.geometry('420x600')
            header=PageHeader(root,'History','A long description of the current view. '*8)
            header.pack(fill='x')
            action=ttk.Button(header.actions,text='Refresh');action.pack()
            label=wrapped_label(root,text='Another long description. '*20,limit=760)
            label.pack(fill='x')
            root.update()
            self.assertTrue(label.winfo_ismapped())
            self.assertGreater(label.winfo_width(),1)
            self.assertEqual(int(label.cget('wraplength')),min(760,max(80,label.winfo_width()-8)))
            root.geometry('340x600');root.update()
            self.assertEqual(int(label.cget('wraplength')),min(760,max(80,label.winfo_width()-8)))
            self.assertLessEqual(label.winfo_width(),420)
            self.assertTrue(action.winfo_exists())
        finally:root.destroy()


if __name__=='__main__':unittest.main()
