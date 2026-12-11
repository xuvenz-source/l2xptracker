"""Editable default prices, independent of current and archived sessions."""
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
from consumable_costs import key,price,activation_price
from workspace_widgets import PageHeader,wrapped_label
from scroll_ui import table_scroll

KINDS=('Item values','Consumable costs')


def default_price_rows(values,query=''):
    words=query.casefold().split()
    return tuple(sorted(((name,cost) for name,cost in values.items()
                         if all(word in name.casefold() for word in words)),
                        key=lambda pair:pair[0].casefold()))


def changed_defaults(values,name,value,*,consumable=False):
    """Validate before publishing; never mutate the caller's mapping."""
    name=key(name)
    if not name:raise ValueError('Enter an item or consumable name.')
    result=dict(values)
    if value.strip():result[name]=(activation_price if consumable else price)(value)
    else:result.pop(name,None)
    return result


class PriceLibraryPage(ttk.Frame):
    def __init__(self,parent,read_defaults,write_defaults):
        super().__init__(parent)
        self.read_defaults=read_defaults;self.write_defaults=write_defaults
        self.row_names={};self.projection=None;self.rendered_kind=None
        PageHeader(self,'Prices & valuations','Manage reusable defaults for future sessions. Current and saved sessions keep their own price snapshots.').pack(fill='x',pady=(0,10))
        controls=ttk.Frame(self);controls.pack(fill='x',pady=(0,6))
        self.kind=tk.StringVar(master=self,value=KINDS[0])
        switch=ttk.Combobox(controls,textvariable=self.kind,values=KINDS,state='readonly',width=18)
        switch.pack(side='left');switch.bind('<<ComboboxSelected>>',self.change_kind)
        ttk.Label(controls,text='Find:').pack(side='left',padx=(12,4))
        self.query=tk.StringVar(master=self)
        ttk.Entry(controls,textvariable=self.query,width=14).pack(side='left',fill='x',expand=True)
        ttk.Button(controls,text='Clear',style='Compact.TButton',command=self.clear_search).pack(side='left',padx=(5,0))
        self.count=tk.StringVar(master=self)
        ttk.Label(controls,textvariable=self.count,style='Muted.TLabel').pack(side='right',padx=(8,0))
        actions=ttk.Frame(self);actions.pack(fill='x',pady=(0,6))
        ttk.Button(actions,text='Add price…',style='Primary.TButton',command=self.add).pack(side='left')
        self.edit_button=ttk.Button(actions,text='Edit selected…',command=self.edit)
        self.edit_button.pack(side='left',padx=6)
        self.remove_button=ttk.Button(actions,text='Remove selected…',command=self.remove)
        self.remove_button.pack(side='left')
        self.help=tk.StringVar(master=self)
        wrapped_label(self,textvariable=self.help).pack(fill='x',pady=(0,8))
        table=ttk.Frame(self);table.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(table,columns=('name','price'),show='headings',selectmode='browse')
        self.tree.heading('name',text='Item name');self.tree.column('name',width=300,minwidth=120)
        self.tree.column('price',width=155,minwidth=110,anchor='e',stretch=False)
        table_scroll(table,self.tree)
        self.tree.bind('<<TreeviewSelect>>',self.selection_changed)
        self.tree.bind('<Double-1>',self.double_click)
        self.tree.bind('<Return>',self.edit_selected_event)
        self.empty_status=tk.StringVar(master=self)
        wrapped_label(self,textvariable=self.empty_status).pack(fill='x',pady=(5,0))
        self.trace=self.query.trace_add('write',self.refresh)
        self.bind('<Destroy>',self.cleanup,add='+')
        self.refresh()

    def cleanup(self,event):
        if event.widget is self:
            try:self.query.trace_remove('write',self.trace)
            except tk.TclError:pass

    @property
    def consumable(self):return self.kind.get()==KINDS[1]

    def selected(self):
        selected=self.tree.selection()
        return self.row_names.get(selected[0]) if selected else None

    def selection_changed(self,*_):
        state='normal' if self.selected() is not None else 'disabled'
        self.edit_button.configure(state=state);self.remove_button.configure(state=state)

    def clear_search(self):
        self.query.set('')

    def change_kind(self,*_):
        self.tree.selection_remove(*self.tree.selection())
        self.refresh()

    def refresh(self,*_,select=None):
        selected=select if select is not None else self.selected()
        defaults=self.read_defaults(self.consumable)
        rows=default_price_rows(defaults,self.query.get())
        kind=self.kind.get()
        rebuilt=self.rendered_kind!=kind or self.projection!=rows
        if rebuilt:
            self.tree.delete(*self.tree.get_children());self.row_names={}
            for i,(name,cost) in enumerate(rows):
                iid=str(i);self.row_names[iid]=name
                self.tree.insert('','end',iid=iid,values=(name,cost))
            self.projection=rows;self.rendered_kind=kind
        self.count.set(f'{len(rows):,} / {len(defaults):,} defaults')
        self.tree.heading('price',text='Adena / activation' if self.consumable else 'Adena / item')
        self.help.set('Enter total Adena per activation, or unit price x units (e.g. 8 x 2). Separate sessions are needed when weapon consumption changes.' if self.consumable else 'Enter expected sale value per item. Estimated loot value is separate from observed Adena.')
        if select is not None or selected is not None:
            iid=next((iid for iid,name in self.row_names.items() if name==selected),None)
            if iid is not None:
                if self.tree.selection()!=(iid,):self.tree.selection_set(iid)
                if rebuilt or select is not None:self.tree.focus(iid);self.tree.see(iid)
            else:
                if self.tree.selection():self.tree.selection_remove(*self.tree.selection())
                self.tree.focus('')
        self.empty_status.set('No defaults yet. Use Add price to create one.' if not defaults else
                              'No matching defaults. Clear or change your search.' if not rows else '')
        self.selection_changed()

    def save(self,name,value):
        try:
            values=changed_defaults(self.read_defaults(self.consumable),name,value,consumable=self.consumable)
            self.write_defaults(self.consumable,values)
        except (OSError,ValueError,RuntimeError) as exc:
            messagebox.showwarning('Default prices',str(exc),parent=self);return False
        if value.strip() and not default_price_rows({key(name):values[key(name)]},self.query.get()):
            self.query.set('')
        self.refresh(select=key(name));return True

    def add(self):
        name=simpledialog.askstring('Add default price','Exact item or consumable name:',parent=self)
        if not name or not key(name):return
        if key(name) in self.read_defaults(self.consumable):
            messagebox.showinfo('Default prices','This name already has a default. Edit its existing entry instead.',parent=self);return
        self.prompt_price(name)

    def prompt_price(self,name):
        hint='Adena per activation (total or unit price x units):' if self.consumable else 'Estimated Adena per item:'
        value=simpledialog.askstring('Default price',hint,initialvalue=self.read_defaults(self.consumable).get(key(name),''),parent=self)
        if value is not None and value.strip():self.save(name,value)

    def edit(self):
        name=self.selected()
        if name is not None:self.prompt_price(name)

    def edit_selected_event(self,event):
        self.edit()
        return 'break'

    def double_click(self,event):
        if self.tree.identify_region(event.x,event.y)=='cell':
            iid=self.tree.identify_row(event.y)
            if iid in self.row_names:
                self.tree.selection_set(iid);self.tree.focus(iid)
                self.edit()
        return 'break'

    def remove(self):
        name=self.selected()
        if name is not None and messagebox.askyesno('Remove default',f'Remove the default price for {name}? Existing sessions are unchanged.',parent=self):
            self.save(name,'')
