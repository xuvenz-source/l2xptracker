import unittest
from unittest.mock import Mock
import tkinter as tk
from tkinter import ttk
from workspace_widgets import fit_columns,reflow_controls,PageHeader,wrapped_label,ResponsiveFields,move_navigation_focus,bind_navigation_focus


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

    def test_hud_order_reflow_is_stable_and_does_not_write_preferences(self):
        from tracker import App
        app=App.__new__(App)
        app._hud_list_columns=None
        app.hud_order_rows=[Mock(winfo_reqwidth=Mock(return_value=195)) for _ in range(5)]
        app.hud_order=['a','b','c','d','e']
        app.apply_hud_config=Mock()
        app.reflow_hud_list(410)
        self.assertEqual(app._hud_list_columns,2)
        app.hud_order_rows[4].grid_configure.assert_called_once_with(row=2,column=0,sticky='w')
        app.reflow_hud_list(420)
        app.hud_order_rows[4].grid_configure.assert_called_once()
        app.reflow_hud_list(210)
        self.assertEqual(app._hud_list_columns,1)
        self.assertEqual(app.hud_order,['a','b','c','d','e'])
        app.apply_hud_config.assert_not_called()

    def test_responsive_fields_stack_and_restore_without_recreating_controls(self):
        form=ResponsiveFields.__new__(ResponsiveFields)
        label=Mock(winfo_reqwidth=Mock(return_value=160))
        control=Mock(winfo_reqwidth=Mock(return_value=180))
        form.fields=[(label,control)];form.stacked=None
        form.winfo_width=Mock(return_value=400);form.columnconfigure=Mock()
        form.reflow()
        control.grid.assert_called_once_with(row=0,column=1,columnspan=1,sticky='ew',pady=3)
        form.winfo_width.return_value=300;form.reflow()
        self.assertTrue(form.stacked)
        control.grid.assert_called_with(row=1,column=0,columnspan=2,sticky='ew',pady=(0,4))
        form.reflow()
        self.assertEqual(control.grid.call_count,2)
        form.winfo_width.return_value=400;form.reflow()
        self.assertFalse(form.stacked)
        self.assertEqual(control.grid.call_count,3)
        control.destroy.assert_not_called()

    def test_mapped_responsive_form_preserves_selected_value_and_widget(self):
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No desktop display')
        try:
            root.geometry('800x400')
            form=ResponsiveFields(root);form.pack(fill='x')
            value=tk.StringVar(master=root,value='large')
            control=form.add('Default widgets per row',
                             ttk.Combobox(form,textvariable=value,values=('compact','large'),
                                          state='readonly',width=22))
            root.update()
            label=form.fields[0][0]
            needed=label.winfo_reqwidth()+control.winfo_reqwidth()+10
            narrow=max(label.winfo_reqwidth(),control.winfo_reqwidth())+4
            root.geometry(f'{needed+80}x400');root.update()
            self.assertFalse(form.stacked)
            root.geometry(f'{narrow}x400');root.update()
            self.assertTrue(form.stacked)
            self.assertEqual(int(control.grid_info()['row']),1)
            self.assertEqual(value.get(),'large')
            self.assertIs(form.fields[0][1],control)
            self.assertTrue(control.winfo_ismapped())
            root.geometry(f'{needed+80}x400');root.update()
            self.assertFalse(form.stacked)
            self.assertEqual(int(control.grid_info()['column']),1)
            self.assertEqual(value.get(),'large')
        finally:root.destroy()

    def test_navigation_arrows_move_focus_without_activation(self):
        buttons={key:Mock() for key in ('a','b','c')}
        self.assertEqual(move_navigation_focus(buttons,'a',-1),'break')
        buttons['c'].focus_set.assert_called_once_with()
        move_navigation_focus(buttons,'c',1)
        buttons['a'].focus_set.assert_called_once_with()
        move_navigation_focus(buttons,'a','last')
        self.assertEqual(buttons['c'].focus_set.call_count,2)
        move_navigation_focus(buttons,'c','first')
        self.assertEqual(buttons['a'].focus_set.call_count,2)
        move_navigation_focus(buttons,'unknown',1)
        for button in buttons.values():button.invoke.assert_not_called()
        bind_navigation_focus(buttons,vertical=True)
        callbacks={call.args[0]:call.args[1] for call in buttons['b'].bind.call_args_list}
        self.assertEqual(set(callbacks),{'<Up>','<Down>','<Home>','<End>'})
        callbacks['<Down>'](None)
        self.assertEqual(buttons['c'].focus_set.call_count,3)

    def test_hud_reorder_reuses_existing_rows_and_resolves_current_index(self):
        from tracker import App
        app=App.__new__(App)
        app.hud_list=Mock(winfo_width=Mock(return_value=500))
        app._hud_rows_parent=app.hud_list
        rows={key:Mock(winfo_reqwidth=Mock(return_value=195)) for key in ('a','b','c')}
        app._hud_rows_by_key=rows;app.hud_order=['a','b','c'];app.apply_hud_config=Mock()
        app.draw_hud_list()
        app.move_hud_key('a',1)
        self.assertEqual(app.hud_order,['b','a','c'])
        self.assertEqual(app.hud_order_rows,[rows['b'],rows['a'],rows['c']])
        app.move_hud_key('a',1)
        self.assertEqual(app.hud_order,['b','c','a'])
        self.assertIs(app.hud_order_rows[2],rows['a'])
        app.move_hud_key('a',1)
        app.move_hud_key('missing',-1)
        self.assertEqual(app.apply_hud_config.call_count,2)
        for row in rows.values():row.destroy.assert_not_called()

    def test_hud_drag_resolves_key_after_order_change(self):
        from tracker import App
        app=App.__new__(App)
        app.hud_order=['b','a','c'];app.hud_drag_key='a'
        app.hud_order_rows=[Mock(winfo_rootx=Mock(return_value=0),
                                 winfo_rooty=Mock(return_value=i*20),
                                 winfo_width=Mock(return_value=100),
                                 winfo_height=Mock(return_value=20)) for i in range(3)]
        app.draw_hud_list=Mock();app.apply_hud_config=Mock()
        app.drop_widget(Mock(x_root=10,y_root=45))
        self.assertEqual(app.hud_order,['b','c','a'])
        self.assertIsNone(app.hud_drag_key)
        app.draw_hud_list.assert_called_once_with()
        app.apply_hud_config.assert_called_once_with()

    def test_target_filters_reflow_without_recreating_entries(self):
        from target_history_ui import TargetHistoryWindow
        page=TargetHistoryWindow.__new__(TargetHistoryWindow)
        page.filter_cells=[Mock(winfo_reqwidth=Mock(return_value=194)) for _ in range(3)]
        page.filter_frame=Mock();page.filter_columns=None
        page.reflow_filters(610)
        self.assertEqual(page.filter_columns,3)
        page.reflow_filters(410)
        self.assertEqual(page.filter_columns,2)
        page.filter_cells[2].grid_configure.assert_called_with(row=1,column=0)
        page.filter_frame.columnconfigure.assert_called_with(2,weight=0,uniform='')
        page.reflow_filters(420)
        self.assertEqual(page.filter_cells[2].grid_configure.call_count,2)
        page.reflow_filters(210)
        self.assertEqual(page.filter_columns,1)
        page.filter_cells[2].grid_configure.assert_called_with(row=2,column=0)
        for cell in page.filter_cells:cell.destroy.assert_not_called()

    def test_clear_target_search_preserves_scope_and_options(self):
        from target_history_ui import TargetHistoryWindow
        page=TargetHistoryWindow.__new__(TargetHistoryWindow)
        page.filters=[Mock(get=Mock(return_value=v)) for v in ('Alpha','','Ore')]
        page.scope_ids=('session-a',);page.include=Mock();page.by_monster=Mock()
        page.sort_column='kills';page.render=Mock()
        page.clear_search()
        page.filters[0].set.assert_called_once_with('')
        page.filters[1].set.assert_not_called()
        page.filters[2].set.assert_called_once_with('')
        page.include.set.assert_not_called();page.by_monster.set.assert_not_called()
        self.assertEqual(page.scope_ids,('session-a',))
        self.assertEqual(page.sort_column,'kills')
        page.render.assert_called_once_with()

    def test_header_reflows_existing_actions_only_at_breakpoint(self):
        header=PageHeader.__new__(PageHeader)
        header.heading=Mock(winfo_width=Mock(return_value=500))
        header.heading_title=Mock(winfo_reqwidth=Mock(return_value=210))
        header.actions=Mock(winfo_reqwidth=Mock(return_value=260))
        header.stacked=False
        header.reflow_header()
        header.actions.grid_configure.assert_not_called()
        header.heading.winfo_width.return_value=400
        header.reflow_header()
        self.assertTrue(header.stacked)
        header.actions.grid_configure.assert_called_once_with(row=1,column=0,columnspan=2,sticky='w',pady=(6,0))
        header.reflow_header()
        header.actions.grid_configure.assert_called_once()
        header.heading.winfo_width.return_value=600
        header.reflow_header()
        self.assertFalse(header.stacked)
        header.actions.grid_configure.assert_called_with(row=0,column=1,columnspan=1,sticky='e',pady=0)
        header.actions.destroy.assert_not_called()

    def test_mapped_header_moves_actions_at_narrow_width(self):
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No desktop display')
        try:
            root.geometry('900x400')
            header=PageHeader(root,'Monster history')
            header.pack(fill='x')
            actions=[ttk.Button(header.actions,text=t,width=18) for t in ('All history','Selected sessions','Refresh')]
            for action in actions:action.pack(side='left')
            root.update()
            title_width=header.heading_title.winfo_reqwidth()
            action_width=header.actions.winfo_reqwidth()
            breakpoint=title_width+action_width+12
            wide=breakpoint+80
            narrow=max(title_width,action_width)+4
            root.geometry(f'{wide}x400');root.update()
            self.assertGreaterEqual(header.heading.winfo_width(),breakpoint)
            self.assertFalse(header.stacked)
            root.geometry(f'{narrow}x400');root.update()
            self.assertLess(header.heading.winfo_width(),breakpoint)
            self.assertTrue(header.stacked)
            self.assertEqual(int(header.actions.grid_info()['row']),1)
            self.assertTrue(all(action.winfo_ismapped() for action in actions))
            root.geometry(f'{wide}x400');root.update()
            self.assertFalse(header.stacked)
            self.assertEqual(int(header.actions.grid_info()['row']),0)
            self.assertTrue(all(action.winfo_ismapped() for action in actions))
        finally:root.destroy()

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
