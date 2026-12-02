"""Eleven editable slots for the other members of a twelve-person party."""
import tkinter as tk
from tkinter import ttk,messagebox
from party import roster,MAX_MEMBERS,load_party_choices,remember_contact
from scroll_ui import ScrollPage
from table_updates import sync_rows

class PartySetup:
    def __init__(self,app,parent=None):
        self.app=app;self.embedded=parent is not None
        win=self.win=parent if self.embedded else tk.Toplevel(app.root)
        if not self.embedded:
            win.title('Party setup');win.transient(app.root);win.geometry('640x590');win.minsize(480,400)
        header=ttk.Frame(win,padding=(12,8));header.pack(fill='x')
        ttk.Label(header,text='Party members',style='Title.TLabel').pack(anchor='w')
        ttk.Label(header,text='Loot is tracked automatically. Configure a roster only for equal-share estimates.',wraplength=650,style='Muted.TLabel').pack(anchor='w',pady=(4,0))
        self.feedback=tk.StringVar(master=win)
        footer=ttk.Frame(win,padding=(12,8));footer.pack(side='bottom',fill='x')
        ttk.Label(footer,textvariable=self.feedback,wraplength=650,style='Muted.TLabel').pack(fill='x',pady=(0,6))
        actions=ttk.Frame(footer,style='Page.Toolbar.TFrame',padding=(6,5));actions.pack(fill='x')
        ttk.Button(actions,text='Clear all slots',command=self.clear,style='Compact.TButton').pack(side='left')
        ttk.Button(actions,text='Revert edits',command=self.sync,style='Compact.TButton').pack(side='left',padx=6)
        ttk.Button(actions,text='Apply party changes',command=self.apply,style='Primary.TButton').pack(side='right')
        self.scroll=ScrollPage(win,padding=12);self.scroll.pack(fill='both',expand=True)
        content=self.scroll.content
        content.columnconfigure(1,weight=1)
        detected=ttk.Frame(content)
        detected.grid(row=0,column=0,columnspan=3,sticky='ew',pady=(0,14))
        ttk.Label(detected,text='Detected loot recipients',style='Section.TLabel').pack(anchor='w')
        ttk.Label(detected,text='Temporary names are session-only. Detection does not establish party duration.',wraplength=580,style='Muted.TLabel').pack(anchor='w',pady=(3,6))
        table=ttk.Frame(detected);table.pack(fill='x')
        self.observed=ttk.Treeview(table,columns=('name','status','items','adena'),show='headings',height=4,selectmode='browse')
        for col,label,width in (('name','Character',155),('status','Status',125),('items','Items',80),('adena','Adena',100)):
            self.observed.heading(col,text=label)
            self.observed.column(col,width=width,minwidth=65,anchor='e' if col in ('items','adena') else 'w')
        scrollbar=ttk.Scrollbar(table,orient='vertical',command=self.observed.yview)
        self.observed.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right',fill='y');self.observed.pack(side='left',fill='x',expand=True)
        self.observed_note=tk.StringVar(master=win)
        ttk.Label(detected,textvariable=self.observed_note,style='Muted.TLabel').pack(anchor='w',pady=(4,0))
        self.save_contact_btn=ttk.Button(detected,text='Remember selected contact',command=self.save_observed_contact,style='Compact.TButton',state='disabled')
        self.save_contact_btn.pack(anchor='w',pady=(5,0))
        self.observed.bind('<<TreeviewSelect>>',lambda _:self.observed_selection())
        self.observed_key=None;self.saved_contacts=set()
        ttk.Label(content,text='Optional configured roster',style='Section.TLabel').grid(row=1,column=0,columnspan=3,sticky='w',pady=(0,8))
        ttk.Label(content,text='You',style='Section.TLabel').grid(row=2,column=0,sticky='w',pady=(0,8))
        ttk.Label(content,text='Always included (your character)',style='Muted.TLabel').grid(row=2,column=1,sticky='w',pady=(0,8))
        self.slots=[];self.combos=[]
        for i in range(MAX_MEMBERS):
            ttk.Label(content,text=f'Party Member {i+1}:').grid(row=i+3,column=0,sticky='w',padx=(0,12),pady=4)
            var=tk.StringVar(master=win);self.slots.append(var)
            combo=ttk.Combobox(content,textvariable=var,state='normal',width=27)
            combo.grid(row=i+3,column=1,sticky='ew',pady=4);self.combos.append(combo)
            combo.bind('<Return>',lambda _:self.apply())
            ttk.Button(content,text='Clear',style='Compact.TButton',command=lambda v=var:v.set('')).grid(row=i+3,column=2,padx=(8,0),pady=4)
        self.sync()
        app.appearance.restyle(win)
    def refresh_choices(self):
        names=load_party_choices();self.saved_contacts={n.casefold() for n in names}
        for combo in self.combos:combo.configure(values=['',*names])
        self.refresh_observed()
    def refresh_observed(self):
        report=self.app.current_party_report()
        rows=tuple((r['name'], 'Configured' if r['configured'] else 'Saved contact' if r['name'].casefold() in self.saved_contacts else 'Temporary',
                    r['items'],r['adena']) for r in report.get('observed_recipients',[]))
        if rows==self.observed_key:return
        sync_rows(self.observed,[(('recipient',name.casefold()),(name,status,f'{items:,}',f'{adena:,}'))
                                for name,status,items,adena in rows])
        self.observed_key=rows
        self.observed_note.set(f'{len(rows):,} observed recipients in this session.' if rows else 'No other loot recipients detected yet.')
        self.observed_selection()

    def observed_selection(self):
        selected=self.observed.selection()
        name=str(self.observed.item(selected[0],'values')[0]) if selected else ''
        self.save_contact_btn.configure(state='normal' if name and name.casefold() not in self.saved_contacts else 'disabled')

    def save_observed_contact(self):
        selected=self.observed.selection()
        if not selected:return
        name=str(self.observed.item(selected[0],'values')[0])
        try:remember_contact(name)
        except (OSError,ValueError) as e:
            messagebox.showwarning('Remember contact',str(e),parent=self.win);return
        self.refresh_choices()
        self.feedback.set(f'{name} saved as a contact. Active and next-session rosters unchanged.')

    def sync(self):
        members=self.app.party_members if self.app.running else self.app.next_party_members
        for i,v in enumerate(self.slots):v.set(members[i] if i<len(members) else '')
        self.refresh_choices()
        self.feedback.set(f'{len(members)+1}/12 configured members including you. Apply only if you want roster-based estimates.')
    def clear(self):
        for v in self.slots:v.set('')
        self.feedback.set('All slots cleared. Apply to disable configured estimates; observed loot tracking continues.')
    def apply(self):
        try:
            values=[v.get().strip() for v in self.slots if v.get().strip()]
            if any(',' in x for x in values):raise ValueError('Enter one character name in each slot.')
            members=roster(','.join(values))
            if len(members)!=len(values):raise ValueError('Do not include yourself or duplicate a character.')
            self.app.apply_party_members(members)
        except (ValueError,OSError,RuntimeError) as e:
            messagebox.showwarning('Party members',str(e),parent=self.win);return
        self.refresh_choices()
        self.feedback.set(f'{len(members)+1}/12 party members. '+('Applied to the active session.' if self.app.running else 'Saved for your next session.'))
        if not self.embedded:self.win.destroy()
