"""Grouped reports with drag-and-drop and original-session review."""
import csv, json
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from pathlib import Path
from history import duration,rate,history_forest,group_drop_plan,Archive,folder_move_plan,folder_options,deletion_plan,AUTO_CHARACTER_DESTINATION
from party import display_rows as party_rows, summary_text as party_summary
from history import consumables_for
from consumable_costs import cost_summary, money, write_cost_csv
from loot_values import loot_summary, unit_label, write_loot_csv
from scroll_ui import table_scroll
from workspace_widgets import PageHeader,wrapped_label
from performance_stats import performance

def filtered_history_paths(paths,records,summaries,query,kind='All entries'):
    """Keep matching rows and their exact ancestor paths, not unrelated children."""
    words=query.casefold().split()
    if not words and kind=='All entries':return paths
    visible=set();matches={}
    for path in paths:
        key=path[-1]
        if key in matches:
            if matches[key]:visible.update(tuple(path[:n]) for n in range(1,len(path)+1))
            continue
        record=records[key];summary=summaries.get(key,{})
        typ=record['kind']
        matches_kind=(kind=='All entries' or
                      kind=='Original sessions' and typ=='original' or
                      kind=='Merged reports' and typ=='merged' or
                      kind=='Needs review' and summary.get('pending',0)>0 or
                      kind=='Checkpoints' and typ=='original' and not summary.get('complete',True))
        haystack=(record['name']+' '+str(summary.get('start',''))+' '+' '.join(summary.get('characters',[]))).casefold()
        matches[key]=matches_kind and all(word in haystack for word in words)
        if matches[key]:
            visible.update(tuple(path[:n]) for n in range(1,len(path)+1))
    return [path for path in paths if tuple(path) in visible]


def history_action_states(kinds):
    """Presentation-only eligibility; archive operations retain their guards."""
    kinds=tuple(kinds)
    one=len(kinds)==1
    reports=bool(kinds) and all(kind in ('original','merged') for kind in kinds)
    original=one and kinds[0]=='original'
    return dict(new_section=True,new_folder=True,destination=True,
                move=bool(kinds),rename=one,delete=bool(kinds),
                merge=len(kinds)>=2 and reports,review=original,
                costs=original,export=one and reports)


def history_sash_position(height,fraction,row_height):
    """Reserve room for session rows first, while retaining a detail area."""
    if height<=1:return None
    minimum=min(max(1,height-65),3*max(1,row_height)+50)
    maximum=max(minimum,height-110)
    return min(height-1,max(minimum,min(maximum,round(height*fraction))))


class FolderPicker(simpledialog.Dialog):
    def __init__(self,parent,records,title,current='',*,automatic=False):
        self.options=folder_options(records);self.current=current
        if automatic:self.options=[(AUTO_CHARACTER_DESTINATION,'Automatic character sections'),*self.options]
        super().__init__(parent,title)
    def body(self,master):
        ttk.Label(master,text='Choose a destination:').pack(anchor='w')
        self.list=tk.Listbox(master,width=55,height=min(12,max(4,len(self.options))),exportselection=False)
        self.list.pack(fill='both',expand=True,pady=6)
        for _,label in self.options:self.list.insert('end',label)
        index=next((i for i,(k,_) in enumerate(self.options) if k==self.current),0)
        self.list.selection_set(index);self.list.see(index)
        self.list.bind('<Double-1>',lambda e:self.ok())
        return self.list
    def validate(self):return bool(self.list.curselection())
    def apply(self):self.result=self.options[self.list.curselection()[0]][0]


class HistoryWindow:
    def __init__(self,app,parent=None):
        self.app=app;self.archive=app.archive;self.embedded=parent is not None;self.win=parent if self.embedded else tk.Toplevel(app.root)
        if not self.embedded:self.win.title('Farming session history');self.win.geometry('1110x710');self.win.minsize(950,600)
        page_header=PageHeader(self.win,'Session history','Browse, organise and compare your recorded farming sessions.')
        page_header.pack(fill='x',pady=(0,10));header=page_header.actions
        ttk.Button(header,text='Refresh',command=self.refresh,style='Compact.TButton').pack(side='right')
        self.expand_sessions_button=ttk.Button(header,text='Expand session list',command=self.toggle_session_list,style='Compact.TButton')
        self.expand_sessions_button.pack(side='right',padx=5)
        if not self.embedded or not hasattr(app,'section_frames'):
            ttk.Button(header,text='Target / kill tracker',command=self.open_target_history,style='Compact.TButton').pack(side='right',padx=5)
        tools=ttk.Frame(self.win,style='Page.Toolbar.TFrame',padding=(6,5));tools.pack(fill='x',pady=(0,4))
        self.action_entries={}
        self.action_menu(tools,'Organise',(
            ('new_section','New section',self.new_section),
            ('new_folder','New folder',self.new_folder),
            ('destination','Save new sessions in…',self.choose_destination),
            None,('move','Move to…',self.move_selected),
            ('rename','Rename…',self.rename),None,
            ('delete','Delete selected…',self.delete_selected)))
        self.action_menu(tools,'Session actions',(
            ('review','Open for review',self.reopen),
            ('costs','Edit values / costs',self.reopen_costs),
            ('merge','Merge selected…',self.merge),
            None,('export','Export CSV…',self.export)))
        self.selection_count=tk.StringVar(master=self.win,value='No selection')
        ttk.Label(tools,textvariable=self.selection_count,style='Page.Caption.TLabel').pack(side='left',padx=6)
        self.archive_count=tk.StringVar(value='')
        ttk.Label(tools,textvariable=self.archive_count,style='Page.Count.TLabel').pack(side='right',padx=4)
        filters=ttk.Frame(self.win,style='Page.Toolbar.TFrame',padding=(6,4));filters.pack(fill='x',pady=(0,4))
        ttk.Label(filters,text='Find:',style='Page.Caption.TLabel').pack(side='left')
        self.search=tk.StringVar(master=self.win);entry=ttk.Entry(filters,textvariable=self.search,width=18);entry.pack(side='left',fill='x',expand=True,padx=5)
        self.kind_filter=tk.StringVar(master=self.win,value='All entries')
        ttk.Combobox(filters,textvariable=self.kind_filter,values=('All entries','Original sessions','Merged reports','Needs review','Checkpoints'),state='readonly',width=17).pack(side='left')
        ttk.Button(filters,text='Clear',style='Compact.TButton',command=self.clear_filters).pack(side='left',padx=5)
        self.search.trace_add('write',self.filter_changed);self.kind_filter.trace_add('write',self.filter_changed)
        self.destination=tk.StringVar(value='New sessions: History root')
        self.drag_hint=tk.StringVar(value='Drag to folders to organise; drag onto sessions to merge.')
        for var in (self.destination,self.drag_hint):
            wrapped_label(self.win,textvariable=var,limit=1000).pack(fill='x',pady=(0,2))
        self.split=ttk.Panedwindow(self.win,orient='vertical');self.split.pack(fill='both',expand=True,pady=(4,0))
        self.session_list_expanded=False;self.split_fraction=.60
        self.split_job=None;self.sash_dragging=False
        frame=ttk.Frame(self.split,height=200);frame.grid_propagate(False)
        self.split.add(frame,weight=3)
        cols=[('kind','Type',85),('start','Started',145),('active','Active time',80),('xp','EXP/hr',85),('ad','Adena/hr',85),('kills','Kills/hr',72),('review','Reviews',65)]
        self.tree=ttk.Treeview(frame,columns=[c[0] for c in cols],show='tree headings',selectmode='extended',height=5)
        self.tree.heading('#0',text='Section / folder / session');self.tree.column('#0',width=235,minwidth=155,stretch=True)
        self.row_records={};self.drag_origin=None;self.drag_ids=[];self.dragging=False;self.drop_row=None
        for c,t,w in cols:self.tree.heading(c,text=t);self.tree.column(c,width=w,minwidth=w,stretch=False)
        table_scroll(frame,self.tree)
        lower=ttk.Frame(self.split,height=150);lower.pack_propagate(False)
        self.detail_pane=lower;self.split.add(lower,weight=2)
        self.detail_tabs=ttk.Notebook(lower,style='Compact.TNotebook');self.detail_tabs.pack(fill='both',expand=True)
        overview=ttk.Frame(self.detail_tabs);loot=ttk.Frame(self.detail_tabs)
        self.detail_tabs.add(overview,text='Summary');self.detail_tabs.add(loot,text='Loot & expenses')
        from session_inventory import SessionInventory
        self.inventory=SessionInventory(self.detail_tabs)
        self.detail_tabs.add(self.inventory,text='Inventory')
        self.detail_tabs.bind('<<NotebookTabChanged>>',self.refresh_inventory_artwork,add='+')
        self.details=tk.StringVar(value='Select a saved session.')
        self.summary_text=tk.Text(overview,height=5,wrap='word',state='disabled',takefocus=True)
        sb=ttk.Scrollbar(overview,orient='vertical',command=self.summary_text.yview);sb.pack(side='right',fill='y')
        self.summary_text.configure(yscrollcommand=sb.set);self.summary_text.pack(fill='both',expand=True)
        # Force display-line metrics after content changes where supported.
        # Tk's asynchronous wrapped-line measurement can leave stale scrollbar fractions.
        self.summary_text.bind('<Configure>',lambda e:self.schedule_summary_sync(),add='+')
        self.summary_sync_job=None;self.summary_rendered=None
        self.summary_trace=self.details.trace_add('write',self.show_summary);self.show_summary()
        self.win.bind('<Destroy>',self.cleanup_summary,add='+')
        self.loot=ttk.Treeview(loot,columns=('who','item','qty'),show='headings',height=5)
        for c,t,w in [('who','Player',125),('item','Item',320),('qty','Quantity / value',230)]:
            self.loot.heading(c,text=t);self.loot.column(c,width=w,minwidth=w,stretch=c=='item')
        table_scroll(loot,self.loot)
        self.tree.tag_configure('drop_target',background='#365e83',foreground='#ffffff')
        self.tree.bind('<ButtonPress-1>',self.drag_start,add='+')
        self.tree.bind('<B1-Motion>',self.drag_motion)
        self.tree.bind('<ButtonRelease-1>',self.drag_end,add='+')
        self.tree.bind('<Escape>',self.cancel_drag)
        self.tree.bind('<Delete>',lambda e:self.delete_selected())
        self.tree.bind('<<TreeviewSelect>>',self.detail)
        self.tree.bind('<<TreeviewSelect>>',self.refresh_action_states,add='+')
        self.split.bind('<Configure>',self.schedule_split_layout,add='+')
        self.split.bind('<Map>',self.schedule_split_layout,add='+')
        self.split.bind('<ButtonPress-1>',self.begin_sash_drag,add='+')
        self.split.bind('<ButtonRelease-1>',self.end_sash_drag,add='+')
        self.split.bind('<Destroy>',self.cleanup_split_layout,add='+')
        self.refresh();self.refresh_action_states()
        if hasattr(app,'appearance'):app.appearance.restyle(self.win)
    def schedule_split_layout(self,event=None):
        if not self.session_list_expanded and not self.sash_dragging and self.split_job is None:
            self.split_job=self.split.after_idle(self.apply_split_layout)

    def apply_split_layout(self):
        self.split_job=None
        if self.session_list_expanded or self.sash_dragging or not self.split.winfo_ismapped():return
        height=self.split.winfo_height()
        try:row_height=int(ttk.Style(self.tree).lookup('Treeview','rowheight') or 24)
        except (TypeError,ValueError):row_height=24
        position=history_sash_position(height,self.split_fraction,row_height)
        if position is not None and abs(self.split.sashpos(0)-position)>1:
            self.split.sashpos(0,position)

    def begin_sash_drag(self,event):
        self.sash_dragging=not self.session_list_expanded and str(self.split.identify(event.x,event.y))=='0'

    def end_sash_drag(self,event):
        if not self.sash_dragging:return
        self.sash_dragging=False
        height=self.split.winfo_height()
        if height>1:self.split_fraction=self.split.sashpos(0)/height
        self.schedule_split_layout()

    def toggle_session_list(self):
        """Maximize the tree without destroying selection, filters or detail tabs."""
        if self.session_list_expanded:
            self.split.add(self.detail_pane,weight=2)
            self.session_list_expanded=False
            self.expand_sessions_button.configure(text='Expand session list')
            self.schedule_split_layout()
        else:
            self.session_list_expanded=True;self.sash_dragging=False
            self.split.forget(self.detail_pane)
            self.expand_sessions_button.configure(text='Show session details')

    def cleanup_split_layout(self,event):
        if event.widget is self.split and self.split_job is not None:
            try:self.split.after_cancel(self.split_job)
            except tk.TclError:pass
            self.split_job=None

    def action_menu(self,parent,label,entries):
        button=ttk.Menubutton(parent,text=label,direction='below')
        menu=tk.Menu(button,tearoff=False,postcommand=self.refresh_action_states)
        button.configure(menu=menu);button.pack(side='left',padx=(0,5))
        for entry in entries:
            if entry is None:menu.add_separator();continue
            key,title,command=entry
            menu.add_command(label=title,command=command)
            self.action_entries[key]=(menu,menu.index('end'))

    def refresh_action_states(self,*_):
        ids=self.selected_records()
        records=getattr(self,'records',{})
        kinds=[records[i]['kind'] for i in ids if i in records]
        states=history_action_states(kinds)
        self.selection_count.set(f'{len(kinds):,} selected' if kinds else 'No selection')
        for key,(menu,index) in self.action_entries.items():
            menu.entryconfigure(index,state='normal' if states[key] else 'disabled')

    def open_target_history(self):
        if self.embedded and hasattr(self.app,'open_target_history_workspace'):
            self.app.open_target_history_workspace();return
        from target_history_ui import TargetHistoryWindow
        current=getattr(self,'target_history_window',None)
        if current is not None and current.win.winfo_exists():
            current.win.lift();current.refresh();return
        self.target_history_window=TargetHistoryWindow(self)

    def refresh_inventory_artwork(self,*_):
        if self.detail_tabs.select()==str(self.inventory):self.inventory.reload_artwork()

    def show_summary(self,*_):
        value=self.details.get()
        if value==self.summary_rendered:return
        self.summary_rendered=None
        self.summary_text.configure(state='normal')
        try:
            self.summary_text.delete('1.0','end')
            self.summary_text.insert('1.0',value)
        finally:self.summary_text.configure(state='disabled')
        self.summary_text.yview_moveto(0)
        self.schedule_summary_sync()
        self.summary_rendered=value
    def cleanup_summary(self,event):
        if event.widget is not self.win:return
        if self.summary_sync_job is not None:
            try:self.summary_text.after_cancel(self.summary_sync_job)
            except tk.TclError:pass
            self.summary_sync_job=None
        if self.summary_trace is not None:
            try:self.details.trace_remove('write',self.summary_trace)
            except tk.TclError:pass
            self.summary_trace=None
    def schedule_summary_sync(self):
        if self.summary_sync_job is None:self.summary_sync_job=self.summary_text.after_idle(self.sync_summary_layout)
    def sync_summary_layout(self):
        self.summary_sync_job=None
        try:
            # The update subcommand synchronises Tk 8.6 text pixel metrics.
            self.summary_text.tk.call(self.summary_text._w,'update')
        except tk.TclError:pass
    def refresh(self,select=None):
        self.cancel_drag()
        try:
            with performance.timed('history_table'):
                records,summaries=self.archive.overview()
            self.records=records;self.summaries=summaries;self.detail_cache=None;self._detail_view=None
            self._history_paths=None
            self.archive_count.set(f'{sum(r["kind"]=="original" for r in records.values()):,} sessions')
            destination=self.archive.default_folder()
            self.destination.set('New sessions: '+('Character section when identified; otherwise History root' if self.archive.automatic_character_folders() else dict(folder_options(self.records)).get(destination,'History root')))
        except Exception as e:messagebox.showerror('History',str(e),parent=self.win);return
        self.render_tree(select)
    def clear_filters(self):
        self._clearing_filters=True
        try:self.search.set('');self.kind_filter.set('All entries')
        finally:self._clearing_filters=False
        self.filter_changed()
    def filtering(self):
        return bool(self.search.get().strip() or self.kind_filter.get()!='All entries') if hasattr(self,'search') else False
    def filter_changed(self,*_):
        if hasattr(self,'records') and not getattr(self,'_clearing_filters',False):
            self.cancel_drag();self.render_tree()
    def history_paths(self):
        """Reuse the hierarchy only for the current immutable overview snapshot."""
        cached=getattr(self,'_history_paths',None)
        if cached is None or cached[0] is not self.records or cached[1] is not self.summaries:
            cached=(self.records,self.summaries,list(history_forest(self.records,self.summaries)))
            self._history_paths=cached
        return cached[2]

    def render_tree(self,select=None):
        old_paths=tuple(self.tree.selection())
        old_records=[self.row_records.get(i) for i in old_paths]
        opened={i for i in self.row_records if self.tree.exists(i) and self.tree.item(i,'open')}
        query=self.search.get();kind=self.kind_filter.get()
        filtering=bool(query.strip() or kind!='All entries')
        if not getattr(self,'_was_filtering',False):self._normal_opened=opened
        if getattr(self,'_was_filtering',False) and not filtering:opened=self._normal_opened
        self._was_filtering=filtering
        self.tree.delete(*self.tree.get_children());self.row_records={}
        preferred={}
        paths=self.history_paths()
        visible=filtered_history_paths(paths,self.records,self.summaries,query,kind)
        total=sum(r['kind']=='original' for r in self.records.values())
        count=f'{len({p[-1] for p in visible if self.records[p[-1]]["kind"]=="original"}):,} / {total:,} sessions' if filtering else f'{total:,} sessions'
        if self.archive_count.get()!=count:self.archive_count.set(count)
        explicit=set(select or ())
        for path in visible:
            i=path[-1];record=self.records[i]
            row=json.dumps(path,separators=(',',':'));parent=json.dumps(path[:-1],separators=(',',':')) if len(path)>1 else ''
            if record['kind']=='folder':
                typ='Section' if not record.get('folder') else 'Folder'
                self.tree.insert(parent,'end',iid=row,text=record['name'],open=filtering or row in opened or i in explicit,values=(typ,'','','','','',''))
            else:
                s=self.summaries[i];t=s['totals']
                typ=f"Report ({len(s['sources'])})" if s['kind']=='merged' else ('Session' if s['complete'] else 'Checkpoint')
                self.tree.insert(parent,'end',iid=row,text=s['name'],open=filtering or row in opened,
                    values=(typ,s['start'].replace('T',' '),duration(s['seconds']),rate(t['You','XP / SP'],s['seconds']),rate(t['You','Adena'],s['seconds']),rate(s['kills'],s['seconds']),s['pending']))
            self.row_records[row]=i;preferred.setdefault(i,row)
        if select is None:
            selected=[r for r in old_paths if r in self.row_records]
            restored={self.row_records[r] for r in selected}
            for i in old_records:
                if i in preferred and i not in restored:
                    selected.append(preferred[i]);restored.add(i)
        else:selected=[preferred[i] for i in dict.fromkeys(select) if i in preferred]
        if selected:
            self.tree.selection_set(*selected);self.tree.focus(selected[0]);self.tree.see(selected[0])
        self.detail()
        self.refresh_action_states()
    def drag_start(self,event):
        self.cancel_drag()
        if self.filtering():return
        row=self.tree.identify_row(event.y)
        if row not in self.row_records or self.tree.identify_region(event.x,event.y) not in ('tree','cell'):return
        # Let disclosure-arrow clicks and modifier selection work normally.
        if 'indicator' in self.tree.identify_element(event.x,event.y) or event.state&0x0005:return
        self.drag_origin=(event.x,event.y)
        rows=self.tree.selection() if row in self.tree.selection() else (row,)
        self.drag_ids=list(dict.fromkeys(self.row_records[r] for r in rows if r in self.row_records))
    def drop_action(self,row):
        target=self.row_records.get(row)
        if not target or target in self.drag_ids:return None
        if self.records[target]['kind']=='folder':
            try:return ('move',target) if folder_move_plan(self.records,self.drag_ids,target) else None
            except ValueError:return None
        if any(self.records[i]['kind']=='folder' for i in self.drag_ids):return None
        if self.records[target]['kind']=='merged':
            try:return ('add',target) if group_drop_plan(self.records,target,self.drag_ids) else None
            except ValueError:return None
        # Don't create a new parent containing an original already included
        # in one of the dragged groups.
        sources=Archive.sources(self.drag_ids,self.records)
        if target in sources:return None
        return ('merge',target)
    def preview_drop_action(self,row):
        # Motion events often arrive many times over the same row. Reuse
        # only the latest preview; the actual release always plans afresh.
        key=(row,tuple(self.drag_ids))
        cached=getattr(self,'_drop_preview',None)
        if cached is not None and cached[0] is self.records and cached[1]==key:
            return cached[2]
        action=self.drop_action(row)
        self._drop_preview=(self.records,key,action)
        return action
    def set_drop_target(self,row):
        if self.drop_row==row:return
        if self.drop_row and self.tree.exists(self.drop_row):
            self.tree.item(self.drop_row,tags=tuple(t for t in self.tree.item(self.drop_row,'tags') if t!='drop_target'))
        self.drop_row=row
        if row:self.tree.item(row,tags=(*self.tree.item(row,'tags'),'drop_target'))
    def drag_motion(self,event):
        if self.drag_origin is None:return
        x,y=self.drag_origin
        if not self.dragging and max(abs(event.x-x),abs(event.y-y))<7:return
        if not self.dragging:
            self.dragging=True
            self.tree.configure(cursor='hand2')
        height=self.tree.winfo_height()
        if event.y<35:self.tree.yview_scroll(-1,'units')
        elif event.y>height-22:self.tree.yview_scroll(1,'units')
        row=self.tree.identify_row(event.y) if 0<=event.x<self.tree.winfo_width() and 0<=event.y<height else ''
        action=self.preview_drop_action(row)
        self.set_drop_target(row if action else None)
        if action:
            verb={'add':'Add to report','merge':'Merge with','move':'Move into'}[action[0]]
            hint=f"{verb} {self.records[action[1]]['name']} — release to confirm."
        else:hint='Drag onto a folder, another session or a compatible report.'
        if self.drag_hint.get()!=hint:self.drag_hint.set(hint)
        return 'break'
    def cancel_drag(self,*_):
        self.set_drop_target(None)
        self._drop_preview=None
        self.drag_origin=None;self.drag_ids=[];self.dragging=False
        self.tree.configure(cursor='')
        self.drag_hint.set('Clear filters to drag or reorganise entries.' if self.filtering() else 'Drag to folders to organise, or to sessions/reports to merge.')
    def drag_end(self,event):
        if not self.dragging:self.cancel_drag();return
        row=self.tree.identify_row(event.y) if 0<=event.x<self.tree.winfo_width() and 0<=event.y<self.tree.winfo_height() else ''
        action=self.drop_action(row);ids=list(self.drag_ids)
        self.cancel_drag()
        if not action:return 'break'
        kind,target=action
        try:
            if kind=='move':
                self.archive.move_entries(ids,target);self.refresh([target])
            elif kind=='add':
                if self.archive.add_to_group(target,ids):self.refresh([target])
            else:
                name=simpledialog.askstring('Merge sessions','Name the parent session:',initialvalue=self.records[target]['name'],parent=self.win)
                if name is not None:
                    group=self.archive.merge([target,*ids],name);self.refresh([group])
        except Exception as e:messagebox.showerror('History',str(e),parent=self.win)
        return 'break'
    def selected_records(self):
        return list(dict.fromkeys(self.row_records[r] for r in self.tree.selection() if r in self.row_records))
    def detail(self,*_):
        ids=self.selected_records()
        view=(tuple(ids),not bool(self.row_records) and self.filtering())
        if getattr(self,'_detail_view',None)==view:return
        self._detail_view=None
        self.loot.delete(*self.loot.get_children())
        inventory=getattr(self,'inventory',None)
        if not ids:
            if inventory is not None:inventory.set_report(None)
            self.detail_cache=None
            self.details.set('No matching entries.' if self.filtering() and not self.row_records else 'Select a saved session to inspect its details.');self._detail_view=view;return
        if len(ids)!=1:
            if inventory is not None:inventory.set_report(None)
            self.detail_cache=None
            self.details.set(f'{len(ids)} selected. Select one to inspect loot, or merge two or more.');self._detail_view=view;return
        record=self.records[ids[0]]
        if record['kind']=='folder':
            if inventory is not None:inventory.set_report(None)
            self.detail_cache=None
            children=[r for r in self.records.values() if r.get('folder')==record['id']]
            self.details.set(f"{record['name']}  |  {sum(r['kind']=='folder' for r in children)} folders  |  {sum(r['kind']!='folder' for r in children)} sessions/reports\nOrganisational folder — statistics are not merged.")
            self._detail_view=view;return
        try:
            if getattr(self,'detail_cache',None) is None or self.detail_cache[0]!=ids[0]:
                self.detail_cache=None
                with performance.timed('history_detail'):
                    self.detail_cache=(ids[0],self.archive.summary(ids[0],include_payload=False))
            s=self.detail_cache[1];t=s['totals']
            if inventory is not None:inventory.set_report(s['loot_report'])
        except Exception as e:
            if inventory is not None:inventory.set_report(None)
            self.details.set('Could not load session details: '+str(e));return
        summary=f"{s['name']}  |  {len(s['sources'])} original session(s)  |  Active {duration(s['seconds'])}  |  EXP {t['You','XP / SP']:,}  |  SP {t['You','SP']:,}  |  Adena {t['You','Adena']:,}\nPending reviews: {s['pending']}  |  Capture/OCR warnings: {s['gaps']}"+('\nExpand the group above to inspect individual sessions.' if s['kind']=='merged' else '')
        names=s.get('characters',[])
        summary+='\nCharacter: '+(', '.join(names) if names else 'Not identified')
        if s.get('character_changed'):summary+=' — character change detected during a source session'
        summary+=f"\nKills: {s['kills']:,} ({rate(s['kills'],s['seconds'])}/h; XP events)"
        valued={(r['who'],r['item']):r for r in s['loot_report']['rows']}
        for (who,item),q in sorted(t.items()):
            if item in ('XP / SP','SP'):continue
            r=valued.get((who,item))
            suffix='' if r is None else (f" | {money(r['value'])} est." if r['priced'] else ' | unpriced')
            if r and r['priced'] and r['unpriced']:suffix+=f" ({r['unpriced']:,} unpriced)"
            self.loot.insert('','end',values=(who,item,f'{q:,}'+suffix))
        summary+='\n'+loot_summary(s['loot_report'],s['seconds'])
        for r in s['consumable_report']['rows']:
            suffix=f" | {money(r['cost'])} Adena known" if r['priced'] else ' | unpriced'
            if r['priced'] and r['unpriced']:suffix+=f" ({r['unpriced']:,} unpriced)"
            self.loot.insert('','end',values=('You','Used: '+r['item'],f"{r['uses']:,} uses"+suffix))
        summary+='\n'+cost_summary(s['consumable_report'],t['You','Adena'],s['seconds'])
        for row in party_rows(s['party']):self.loot.insert('','end',values=row)
        m=s.get('monsters',{})
        if m.get('counts') or m.get('unknown'):
            summary+='\nMonster kills: '+', '.join(f'{name}: {n:,}' for name,n in m.get('counts',{}).items())+f" | Unidentified: {m.get('unknown',0):,}"
        extra=party_summary(s['party'])
        if extra:summary+='\n'+extra
        self.details.set(summary);self._detail_view=view
    def single(self):
        ids=self.selected_records()
        if len(ids)!=1:messagebox.showinfo('History','Select exactly one entry.',parent=self.win);return None
        return ids[0]
    def selected_folder(self):
        ids=self.selected_records()
        if len(ids)!=1:return ''
        r=self.records[ids[0]]
        return r['id'] if r['kind']=='folder' else r.get('folder','')
    def make_folder(self,parent,title):
        name=simpledialog.askstring(title,'Name:',parent=self.win)
        if name is None:return
        try:i=self.archive.create_folder(name,parent);self.refresh([i])
        except Exception as e:messagebox.showerror(title,str(e),parent=self.win)
    def new_section(self):self.make_folder('','New character / section')
    def new_folder(self):self.make_folder(self.selected_folder(),'New folder')
    def move_selected(self):
        ids=self.selected_records()
        if not ids:return
        picker=FolderPicker(self.win,self.records,'Move selected entries',self.selected_folder())
        if picker.result is None:return
        try:self.archive.move_entries(ids,picker.result);self.refresh(ids)
        except Exception as e:messagebox.showerror('Move',str(e),parent=self.win)
    def choose_destination(self):
        current=AUTO_CHARACTER_DESTINATION if self.archive.automatic_character_folders() else self.archive.default_folder()
        picker=FolderPicker(self.win,self.records,'Save new sessions in',current,automatic=True)
        if picker.result is None:return
        try:self.archive.set_default_folder(picker.result);self.refresh()
        except Exception as e:messagebox.showerror('New sessions',str(e),parent=self.win)
    def delete_selected(self):
        ids=self.selected_records()
        if not ids:return
        current=getattr(self.app,'session_id',None)
        protected=[current] if self.app.running or self.app.pending else []
        try:removed,_,_=deletion_plan(self.records,ids,protected)
        except ValueError as e:messagebox.showwarning('Delete',str(e),parent=self.win);return
        originals=sum(self.records[i]['kind']=='original' for i in removed)
        groups=sum(self.records[i]['kind']=='merged' for i in removed)
        folders=sum(self.records[i]['kind']=='folder' for i in removed)
        if not messagebox.askyesno('Delete selected entries',f'Delete {originals} saved session(s), {groups} merged report(s) and {folders} folder(s)?\n\nDeleted sessions are permanently removed from all reports. Deleting a report keeps its original sessions. Deleting a folder moves its remaining contents up one level.',parent=self.win):return
        try:
            removed=self.archive.delete_entries(ids,protected)
            if current in removed:self.app.clear_deleted_session()
            self.refresh()
        except Exception as e:messagebox.showerror('Delete',str(e),parent=self.win)
    def rename(self):
        i=self.single()
        if not i:return
        n=simpledialog.askstring('Rename entry','Name:',initialvalue=self.records[i]['name'],parent=self.win)
        if n is None:return
        try:self.archive.rename(i,n);self.refresh([i])
        except Exception as e:messagebox.showerror('Rename',str(e),parent=self.win)
    def merge(self):
        ids=self.selected_records()
        if len(ids)<2:messagebox.showinfo('Merge','Select at least two entries with Ctrl or Shift.',parent=self.win);return
        if any(self.records[i]['kind']=='folder' for i in ids):messagebox.showinfo('Merge','Select sessions or merged reports, not organisational folders.',parent=self.win);return
        n=simpledialog.askstring('Merge sessions','Name the parent session:',parent=self.win)
        if n is None:return
        try:i=self.archive.merge(ids,n);self.refresh([i])
        except Exception as e:messagebox.showerror('Merge',str(e),parent=self.win)
    def reopen(self):
        i=self.single()
        if not i:return
        if self.records[i]['kind']!='original':messagebox.showinfo('Review','Expand the group and select an original session to correct reviews. Parent totals update automatically.',parent=self.win);return
        if self.app.restore_session(i):
            if not self.embedded:self.win.destroy()
            self.app.open_reviews()
    def reopen_costs(self):
        i=self.single()
        if not i:return
        if self.records[i]['kind']!='original':
            messagebox.showinfo('Consumable costs','Expand the group and open an original session to edit its costs.',parent=self.win);return
        if self.app.restore_session(i):
            if not self.embedded:self.win.destroy()
            self.app.navigate('loot')
    def export(self):
        i=self.single()
        if not i:return
        if self.records[i]['kind']=='folder':messagebox.showinfo('Export','Select a session or merged report to export.',parent=self.win);return
        s=self.archive.summary(i);path=filedialog.asksaveasfilename(parent=self.win,defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='l2-history.csv')
        if not path:return
        try:
            with open(path,'w',newline='',encoding='utf-8-sig') as f:
                w=csv.writer(f);w.writerow(['timestamp','type','player','item','quantity_or_xp','sp','raw_text']);w.writerows(s['events'])
            with open(str(Path(path).with_suffix(''))+'-summary.csv','w',newline='',encoding='utf-8-sig') as f:
                w=csv.writer(f);t=s['totals'];w.writerow(['name','active_seconds','xp','sp','adena','xp_per_hour','adena_per_hour','kills','kills_per_hour','pending_reviews']);w.writerow([s['name'],s['seconds'],t['You','XP / SP'],t['You','SP'],t['You','Adena'],rate(t['You','XP / SP'],s['seconds']),rate(t['You','Adena'],s['seconds']),s['kills'],rate(s['kills'],s['seconds']),s['pending']])
            write_cost_csv(str(Path(path).with_suffix(''))+'-consumables.csv',s['consumable_report'])
            write_loot_csv(str(Path(path).with_suffix(''))+'-loot-values.csv',s['loot_report'])
            messagebox.showinfo('Export','Events, summary, consumable costs and loot values exported.',parent=self.win)
        except Exception as e:messagebox.showerror('Export',str(e),parent=self.win)
