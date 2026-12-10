"""Shared workspace presentation primitives; no application state or persistence."""
import tkinter as tk
from tkinter import ttk


def fit_columns(width,cell_width,maximum):
    """Bound the number of fixed-width controls that fit a content area."""
    return max(1,min(maximum,max(0,int(width))//max(1,cell_width)))


def wrapped_label(parent,*,limit=760,margin=8,style='Muted.TLabel',**options):
    """Use actual allocated width, without requesting an endless wider layout."""
    label=ttk.Label(parent,style=style,wraplength=limit,**options)
    def resize(event=None):
        allocated=label.winfo_width() if event is None or event.type!=tk.EventType.Configure else event.width
        if allocated<=1:return
        width=min(limit,max(80,allocated-margin))
        if int(label.cget('wraplength'))!=width:label.configure(wraplength=width)
    label.bind('<Configure>',resize,add='+')
    label.bind('<Map>',resize,add='+')
    return label


class PageHeader(ttk.Frame):
    """Consistent title, optional status/actions and responsive help line."""
    def __init__(self,parent,title,description='',*,padding=0):
        super().__init__(parent,padding=padding)
        heading=ttk.Frame(self);heading.pack(fill='x')
        ttk.Label(heading,text=title,style='Title.TLabel').pack(side='left')
        self.actions=ttk.Frame(heading);self.actions.pack(side='right')
        if description:
            wrapped_label(self,text=description).pack(fill='x',pady=(3,0))
        ttk.Separator(self).pack(fill='x',pady=(8,0))


def reflow_controls(cells,columns,footer=None):
    """Move existing controls without resetting their values or bindings."""
    for i,cell in enumerate(cells):
        cell.grid_configure(row=i//columns,column=i%columns,sticky='w')
    if footer is not None:
        footer.grid_configure(row=(len(cells)+columns-1)//columns,column=0,columnspan=columns)
