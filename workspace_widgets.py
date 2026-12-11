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
        self.heading=ttk.Frame(self);self.heading.pack(fill='x')
        self.heading.columnconfigure(0,weight=1)
        self.heading_title=ttk.Label(self.heading,text=title,style='Title.TLabel')
        self.heading_title.grid(row=0,column=0,sticky='w')
        self.actions=ttk.Frame(self.heading);self.actions.grid(row=0,column=1,sticky='e')
        self.stacked=False
        for widget in (self.heading,self.heading_title,self.actions):
            widget.bind('<Configure>',self.reflow_header,add='+')
            widget.bind('<Map>',self.reflow_header,add='+')
        if description:
            wrapped_label(self,text=description).pack(fill='x',pady=(3,0))
        ttk.Separator(self).pack(fill='x',pady=(8,0))


    def reflow_header(self,event=None):
        """Keep action widgets intact and move their container below the title."""
        width=self.heading.winfo_width()
        if width<=1:return
        title_width=self.heading_title.winfo_reqwidth()
        action_width=self.actions.winfo_reqwidth()
        stacked=action_width>1 and width<title_width+action_width+12
        if stacked==self.stacked:return
        self.stacked=stacked
        self.heading_title.grid_configure(columnspan=2 if stacked else 1)
        self.actions.grid_configure(row=1 if stacked else 0,
                                    column=0 if stacked else 1,
                                    columnspan=2 if stacked else 1,
                                    sticky='w' if stacked else 'e',
                                    pady=(6,0) if stacked else 0)


def reflow_controls(cells,columns,footer=None):
    """Move existing controls without resetting their values or bindings."""
    for i,cell in enumerate(cells):
        cell.grid_configure(row=i//columns,column=i%columns,sticky='w')
    if footer is not None:
        footer.grid_configure(row=(len(cells)+columns-1)//columns,column=0,columnspan=columns)


class ResponsiveFields(ttk.Frame):
    """Keep labelled controls side-by-side or stack them at their native widths."""
    def __init__(self,parent):
        super().__init__(parent)
        self.fields=[];self.stacked=None
        self.columnconfigure(0,weight=0)
        self.columnconfigure(1,weight=1)
        self.bind('<Configure>',self.reflow,add='+')
        self.bind('<Map>',self.reflow,add='+')

    def add(self,title,control):
        if control.master is not self:raise ValueError('Field must belong to this form')
        label=ttk.Label(self,text=title)
        self.fields.append((label,control))
        self.stacked=None
        self.layout_fields(False)
        return control

    def reflow(self,event=None):
        if not self.fields:return
        width=self.winfo_width()
        if width<=1:return
        needed=max(label.winfo_reqwidth() for label,_ in self.fields)+max(
            control.winfo_reqwidth() for _,control in self.fields)+10
        self.layout_fields(width<needed)

    def layout_fields(self,stacked):
        if stacked==self.stacked:return
        self.stacked=stacked
        self.columnconfigure(0,weight=1 if stacked else 0)
        self.columnconfigure(1,weight=0 if stacked else 1)
        for i,(label,control) in enumerate(self.fields):
            label.grid(row=i*2 if stacked else i,column=0,columnspan=2 if stacked else 1,
                       sticky='w',padx=0 if stacked else (0,10),pady=(4,0) if stacked else 3)
            control.grid(row=i*2+1 if stacked else i,column=0 if stacked else 1,
                         columnspan=2 if stacked else 1,sticky='ew',pady=(0,4) if stacked else 3)


def move_navigation_focus(buttons,key,direction):
    """Move focus within one visible navigation group, without activating pages."""
    keys=list(buttons)
    if key not in buttons:return 'break'
    if direction=='first':index=0
    elif direction=='last':index=len(keys)-1
    else:index=(keys.index(key)+direction)%len(keys)
    buttons[keys[index]].focus_set()
    return 'break'


def bind_navigation_focus(buttons,*,vertical=False):
    """Local arrow/Home/End shortcuts; normal Tab and button activation remain."""
    directions={'<Up>':-1,'<Down>':1} if vertical else {'<Left>':-1,'<Right>':1}
    directions.update({'<Home>':'first','<End>':'last'})
    for key,button in buttons.items():
        for sequence,direction in directions.items():
            button.bind(sequence,lambda event,k=key,d=direction:move_navigation_focus(buttons,k,d),add='+')


def history_sash_position(height,fraction,row_height):
    """Reserve room for session rows first, while retaining a detail area."""
    if height<=1:return None
    minimum=min(max(1,height-65),3*max(1,row_height)+50)
    maximum=max(minimum,height-110)
    return min(height-1,max(minimum,min(maximum,round(height*fraction))))
