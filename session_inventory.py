"""Read-only inventory tab for one original session or deduplicated merged report.

Use the typed item report, not mixed XP/cash/consumable totals. No changes
to the stored events, valuations, attribution or character identities.
"""
from collections import Counter
import tkinter as tk
from tkinter import ttk
from inventory_tiles import ItemIcons,LootTileGrid,LootPageCache,inventory_columns
from settings import settings_path


def session_inventory(report):
    """Exact item names and distinct recipients, with personal loot first."""
    groups={'You':Counter()}
    for row in report.get('rows',()):
        who,item,qty=row.get('who'),row.get('item'),row.get('qty')
        if (not isinstance(who,str) or not who.strip() or
                not isinstance(item,str) or not item.strip() or
                type(qty) is not int or qty<=0):
            continue
        recipient='You' if who.casefold()=='you' else who
        groups.setdefault(recipient,Counter())[item]+=qty
    return dict(sorted(groups.items(),key=lambda pair:(pair[0]!='You',pair[0].casefold(),pair[0])))


class SessionInventory(ttk.Frame):
    def __init__(self,parent):
        super().__init__(parent,padding=5)
        self.groups=session_inventory({});self.page=0;self.pages=LootPageCache()
        self.logical_page=None;self.pending=None
        controls=ttk.Frame(self);controls.pack(fill='x')
        self.recipient=tk.StringVar(master=self,value='You')
        ttk.Label(controls,text='Recipient:').pack(side='left')
        self.recipients=ttk.Combobox(controls,textvariable=self.recipient,state='readonly',values=('You',),width=18)
        self.recipients.pack(side='left',padx=(4,8));self.recipients.bind('<<ComboboxSelected>>',self.reset)
        self.query=tk.StringVar(master=self)
        ttk.Label(controls,text='Find:').pack(side='left')
        ttk.Entry(controls,textvariable=self.query,width=18).pack(side='left',fill='x',expand=True,padx=4)
        self.order=tk.StringVar(master=self,value='quantity')
        order=ttk.Combobox(controls,textvariable=self.order,state='readonly',values=('quantity','name'),width=10)
        order.pack(side='left',padx=4);order.bind('<<ComboboxSelected>>',self.reset)
        self.compact=tk.BooleanVar(master=self,value=True)
        ttk.Checkbutton(controls,text='Inventory',variable=self.compact,command=self.layout).pack(side='right')
        nav=ttk.Frame(self);nav.pack(fill='x',pady=4)
        self.previous=ttk.Button(nav,text='‹ Previous',command=lambda:self.move(-1));self.previous.pack(side='left')
        self.next=ttk.Button(nav,text='Next ›',command=lambda:self.move(1));self.next.pack(side='right')
        self.status=tk.StringVar(master=self)
        ttk.Label(nav,textvariable=self.status).pack(side='left',expand=True)
        ttk.Label(self,text='Hover or focus an item to see its exact quantity. Only recorded item acquisitions are included.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        self.canvas=tk.Canvas(self,highlightthickness=0)
        sb=ttk.Scrollbar(self,orient='vertical',command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');self.canvas.pack(fill='both',expand=True)
        self.grid_view=LootTileGrid(self.canvas,ItemIcons(settings_path().with_name('item-icons')),columns=10,compact=True)
        window=self.canvas.create_window(0,0,window=self.grid_view,anchor='nw')
        self.grid_view.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda e:self.resize_inventory(window,e.width))
        self.trace=self.query.trace_add('write',self.schedule)
        self.bind('<Destroy>',self.cleanup,add='+')
        self.render()

    def resize_inventory(self,window,width):
        self.canvas.itemconfigure(window,width=width)
        self.grid_view.reflow(width,10 if self.compact.get() else 4)

    def cleanup(self,event):
        if event.widget is not self:return
        self.cancel()
        try:self.query.trace_remove('write',self.trace)
        except tk.TclError:pass
        self.groups={};self.pages.invalidate()

    def cancel(self):
        if self.pending is not None:
            token=self.pending;self.pending=None
            try:self.after_cancel(token)
            except tk.TclError:pass

    def schedule(self,*_):
        self.cancel();self.pending=self.after(120,self.reset)

    def set_report(self,report):
        groups=session_inventory(report or {})
        if groups==self.groups:return
        self.groups=groups;self.pages.invalidate()
        self.recipients.configure(values=tuple(groups))
        if self.recipient.get() not in groups:self.recipient.set('You')
        self.page=0;self.logical_page=None;self.render()

    def reload_artwork(self):
        self.grid_view.reload_icons();self.render()

    def reset(self,*_):
        self.page=0;self.render()

    def move(self,delta):
        self.page+=delta;self.render()

    def layout(self):
        compact=self.compact.get()
        self.grid_view.set_compact(compact,inventory_columns(self.canvas.winfo_width(),compact,10 if compact else 4))
        self.logical_page=None;self.render()

    def render(self):
        self.cancel()
        who=self.recipient.get()
        loot=self.groups.get(who,{})
        query=self.query.get();order=self.order.get()
        page=self.pages.get(loot,query,order,self.page)
        self.page=page['page']
        self.status.set(f"{page['matching']:,} / {len(loot):,} items · {self.page+1}/{page['pages']}")
        self.previous.configure(state='normal' if self.page else 'disabled')
        self.next.configure(state='normal' if self.page+1<page['pages'] else 'disabled')
        self.grid_view.update_page(page['tiles'])
        logical=(who,query.strip().casefold(),order,self.page)
        if logical!=self.logical_page:self.canvas.yview_moveto(0)
        self.logical_page=logical
