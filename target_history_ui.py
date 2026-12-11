"""On-demand, read-only target history; no automatic archive scan per UI tick."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from inventory_tiles import ItemIcons,LootTileGrid,LootPageCache,inventory_columns,import_item_icon,remove_item_icon
from settings import settings_path
from target_history import filter_targets,sort_targets,target_row_key,visible_totals,REASON_LABELS,comparison_metrics,comparison_text,loot_overview,session_projection,table_projection,association_coverage,association_text,monster_rollup
from scroll_ui import table_scroll
from workspace_widgets import PageHeader,wrapped_label,fit_columns,history_sash_position

TARGET_COLUMNS=(('character','Character',160),('target','Monster',180),('kills','Est. kills',80),('xp','XP',100),('sp','SP',80),('adena','Adena',100),('sessions','Sessions',70))


class TargetHistoryWindow:
    def __init__(self,history,parent=None):
        self.history=history;self.archive=history.archive;self.embedded=parent is not None
        self.win=parent if self.embedded else tk.Toplevel(history.win)
        if not self.embedded:
            self.win.title('Target history & kill tracker — experimental')
            self.win.geometry('1000x680');self.win.minsize(760,520)
        self.icon_import_job=None;self.icon_import_result=None
        self.report=None;self.coverage=None;self.visible=[];self.sessions=[]
        self.table_projection=None;self.filter_job=None;self.loot_job=None
        self.session_projection=();self.session_row_key=None
        self.win.bind('<Destroy>',self.on_destroy,add='+')
        self.sort_column='target';self.sort_descending=False
        self.monster_coverage=None
        self.scope_ids=None
        self.loot_page=0;self.loot_key=None;self.loot_row=None
        self.loot_pages=LootPageCache();self.loot_view_key=None
        page_header=PageHeader(self.win,'Monster history','Estimated kills are personal XP/SP reward events. Target associations are not confirmed enemy deaths.',padding=(4,0))
        page_header.pack(fill='x',pady=(0,8));header=page_header.actions
        ttk.Button(header,text='Refresh',command=self.refresh).pack(side='right')
        if self.embedded:
            ttk.Button(header,text='Item artwork →',command=lambda:history.app.navigate('item_library')).pack(side='right',padx=4)
        else:
            self.icon_import_button=ttk.Button(header,text='Install icon pack…',command=self.install_icon_pack)
            self.icon_import_button.pack(side='right',padx=4)
        ttk.Button(header,text='Selected sessions',command=self.use_selected).pack(side='right',padx=4)
        ttk.Button(header,text='All history',command=self.use_all).pack(side='right',padx=4)
        filters=ttk.Frame(self.win,padding=(10,6));filters.pack(fill='x')
        self.filters=[];self.filter_traces=[];self.filter_cells=[];self.filter_columns=None
        for i,label in enumerate(('Character','Monster','Loot item')):
            cell=ttk.Frame(filters);self.filter_cells.append(cell)
            cell.grid(row=0,column=i,sticky='ew',padx=(0,6))
            ttk.Label(cell,text=label).pack(anchor='w')
            var=tk.StringVar(master=self.win);self.filters.append(var)
            entry=ttk.Entry(cell,textvariable=var,width=17)
            entry.pack(fill='x',expand=True)
            self.filter_traces.append((var,var.trace_add('write',self.schedule_filter)))
        self.filter_frame=filters
        for i in range(3):filters.columnconfigure(i,weight=1,uniform='target_filters')
        filters.bind('<Configure>',lambda e:self.reflow_filters(e.width),add='+')
        modes=ttk.Frame(self.win,padding=(10,0));modes.pack(fill='x')
        self.include=tk.BooleanVar(master=self.win,value=False)
        ttk.Checkbutton(modes,text='Include unattributed',variable=self.include,command=self.render).pack(side='left',padx=(0,10))
        self.by_monster=tk.BooleanVar(master=self.win,value=True)
        ttk.Checkbutton(modes,text='Combine matching characters by monster',variable=self.by_monster,command=self.render).pack(side='left')
        ttk.Button(modes,text='Clear search',style='Compact.TButton',command=self.clear_search).pack(side='right')
        self.status=tk.StringVar(master=self.win,value='')
        wrapped_label(self.win,textvariable=self.status,limit=900,style='TLabel').pack(fill='x',padx=4)
        self.coverage_label=tk.StringVar(master=self.win,value='')
        wrapped_label(self.win,textvariable=self.coverage_label,limit=900).pack(fill='x',padx=4)
        views=ttk.Frame(self.win,padding=(10,0));views.pack(fill='x',pady=(3,0))
        ttk.Label(views,text='View:',style='Muted.TLabel').pack(side='left',padx=(0,5))
        self.view_choice=tk.StringVar(master=self.win,value='Split')
        for label in ('Split','Monster list','Details'):
            ttk.Radiobutton(views,text=label,value=label,variable=self.view_choice,
                            command=self.change_pane_view).pack(side='left',padx=(0,8))
        split=ttk.Panedwindow(self.win,orient='vertical');split.pack(fill='both',expand=True,padx=10,pady=4)
        self.split=split;self.pane_view='Split';self.split_fraction=.55
        self.split_job=None;self.sash_dragging=False
        top=ttk.Frame(split,height=200);top.grid_propagate(False)
        self.list_pane=top;split.add(top,weight=3)
        columns=TARGET_COLUMNS
        self.tree=ttk.Treeview(top,columns=[x[0] for x in columns],show='headings',selectmode='browse')
        for key,title,width in columns:
            self.tree.heading(key,text=title,command=lambda k=key:self.sort_by(k));self.tree.column(key,width=width,minwidth=55,stretch=key in ('character','target'))
        self.refresh_sort_headers()
        table_scroll(top,self.tree)
        bottom=ttk.Frame(split,height=170);bottom.pack_propagate(False)
        self.detail_pane=bottom;split.add(bottom,weight=2)
        self.detail=tk.StringVar(master=self.win,value='Select a target or unattributed row.')
        wrapped_label(bottom,textvariable=self.detail,limit=900,style='TLabel').pack(fill='x')
        self.character_coverage=tk.StringVar(master=self.win,value='')
        wrapped_label(bottom,textvariable=self.character_coverage,limit=900).pack(fill='x')
        self.yield_summary=tk.StringVar(master=self.win,value='')
        wrapped_label(bottom,textvariable=self.yield_summary,limit=900).pack(fill='x',pady=(2,4))
        details=ttk.Panedwindow(bottom,orient='horizontal');details.pack(fill='both',expand=True)
        session_frame=ttk.Frame(details);details.add(session_frame,weight=1)
        ttk.Label(session_frame,text='Original sessions').pack(anchor='w')
        self.locate_button=ttk.Button(session_frame,text='Locate selected session',style='Compact.TButton',command=self.locate_session,state='disabled')
        self.locate_button.pack(side='bottom',anchor='w',pady=(4,0))
        self.session_list=tk.Listbox(session_frame,exportselection=False,height=6)
        sb=ttk.Scrollbar(session_frame,orient='vertical',command=self.session_list.yview)
        self.session_list.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');self.session_list.pack(fill='both',expand=True)
        self.session_list.bind('<Double-1>',self.locate_pointer_session)
        self.session_list.bind('<Return>',self.locate_session_event)
        self.session_list.bind('<<ListboxSelect>>',self.sync_session_action)
        loot_frame=ttk.Frame(details);details.add(loot_frame,weight=2)
        ttk.Label(loot_frame,text='Associated personal loot').pack(anchor='w')
        wrapped_label(loot_frame,text='Hover or focus for exact quantity. Right-click or Shift+F10 to manage artwork.',limit=450).pack(fill='x')
        self.loot_summary=tk.StringVar(master=self.win,value='')
        wrapped_label(loot_frame,textvariable=self.loot_summary,limit=450,style='TLabel').pack(fill='x')
        loot_controls=ttk.Frame(loot_frame);loot_controls.pack(fill='x',pady=3)
        self.loot_query=tk.StringVar(master=self.win,value='')
        self.loot_order=tk.StringVar(master=self.win,value='quantity')
        ttk.Label(loot_controls,text='Find:').pack(side='left')
        ttk.Entry(loot_controls,textvariable=self.loot_query,width=12).pack(side='left',fill='x',expand=True,padx=3)
        self.compact_loot=tk.BooleanVar(master=self.win,value=True)
        ttk.Checkbutton(loot_controls,text='Inventory',variable=self.compact_loot,command=self.change_loot_layout).pack(side='right')
        order=ttk.Combobox(loot_controls,textvariable=self.loot_order,values=('quantity','name'),state='readonly',width=9)
        order.pack(side='left',padx=2)
        order.bind('<<ComboboxSelected>>',self.reset_loot_page)
        self.filter_traces.append((self.loot_query,self.loot_query.trace_add('write',self.schedule_loot)))
        page_controls=ttk.Frame(loot_frame);page_controls.pack(fill='x')
        self.loot_previous=ttk.Button(page_controls,text='‹ Previous',command=lambda:self.move_loot_page(-1))
        self.loot_previous.pack(side='left')
        self.loot_next=ttk.Button(page_controls,text='Next ›',command=lambda:self.move_loot_page(1))
        self.loot_next.pack(side='right')
        self.loot_page_label=tk.StringVar(master=self.win,value='')
        ttk.Label(page_controls,textvariable=self.loot_page_label).pack(side='left',expand=True)
        cv=tk.Canvas(loot_frame,highlightthickness=0)
        self.loot_canvas=cv
        scroll=ttk.Scrollbar(loot_frame,orient='vertical',command=cv.yview)
        cv.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');cv.pack(fill='both',expand=True)
        self.grid=LootTileGrid(cv,ItemIcons(settings_path().with_name('item-icons')),on_icon_import=self.assign_icon,on_icon_remove=self.remove_icon,columns=6,compact=True)
        window=cv.create_window(0,0,anchor='nw',window=self.grid)
        self.grid.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')))
        cv.bind('<Configure>',lambda e:self.resize_inventory(window,e.width))
        self.tree.bind('<<TreeviewSelect>>',self.show_detail)
        split.bind('<Configure>',self.schedule_split_layout,add='+')
        split.bind('<Map>',self.schedule_split_layout,add='+')
        split.bind('<ButtonPress-1>',self.begin_sash_drag,add='+')
        split.bind('<ButtonRelease-1>',self.end_sash_drag,add='+')
        if hasattr(history.app,'appearance'):history.app.appearance.restyle(self.win)
        self.refresh()

    def change_pane_view(self):
        mode=self.view_choice.get()
        if mode==self.pane_view or mode not in ('Split','Monster list','Details'):return
        self.cancel_job('split_job');self.sash_dragging=False
        # Pane identities and all contained controls are retained.
        panes=tuple(str(p) for p in self.split.panes())
        if mode=='Monster list':
            if str(self.detail_pane) in panes:self.split.forget(self.detail_pane)
            if str(self.list_pane) not in panes:self.split.add(self.list_pane,weight=3)
        elif mode=='Details':
            if str(self.list_pane) in panes:self.split.forget(self.list_pane)
            if str(self.detail_pane) not in panes:self.split.add(self.detail_pane,weight=2)
        else:
            if str(self.list_pane) not in panes:self.split.insert(0,self.list_pane,weight=3)
            if str(self.detail_pane) not in panes:self.split.add(self.detail_pane,weight=2)
        self.pane_view=mode
        self.schedule_split_layout()

    def schedule_split_layout(self,event=None):
        if self.pane_view=='Split' and not self.sash_dragging and self.split_job is None:
            self.split_job=self.win.after_idle(self.apply_split_layout)

    def apply_split_layout(self):
        self.split_job=None
        if self.pane_view!='Split' or self.sash_dragging or not self.split.winfo_ismapped():return
        try:row_height=int(ttk.Style(self.tree).lookup('Treeview','rowheight') or 24)
        except (TypeError,ValueError):row_height=24
        position=history_sash_position(self.split.winfo_height(),self.split_fraction,row_height)
        if position is not None and abs(self.split.sashpos(0)-position)>1:
            self.split.sashpos(0,position)

    def begin_sash_drag(self,event):
        self.sash_dragging=self.pane_view=='Split' and str(self.split.identify(event.x,event.y))=='0'

    def end_sash_drag(self,event):
        if not self.sash_dragging:return
        self.sash_dragging=False
        height=self.split.winfo_height()
        if height>1:self.split_fraction=self.split.sashpos(0)/height
        self.schedule_split_layout()

    def cancel_job(self,name):
        job=getattr(self,name,None)
        if job is not None:
            setattr(self,name,None)
            self.win.after_cancel(job)

    def on_destroy(self,event):
        if event.widget is not self.win:return
        for name in ('filter_job','loot_job','icon_import_job','split_job'):
            try:self.cancel_job(name)
            except tk.TclError:pass
        # Tk variable traces retain bound methods even after widget
        # destruction. Release only our own traces and owner reference.
        traces=getattr(self,'filter_traces',[])
        self.filter_traces=[]
        for variable,token in traces:
            try:variable.trace_remove('write',token)
            except tk.TclError:pass
        history=getattr(self,'history',None)
        if getattr(history,'target_history_window',None) is self:
            history.target_history_window=None
        # Release potentially large archive projections and PIL images
        # even if an external reference to the closed window remains.
        self.report=None;self.coverage=None;self.monster_coverage=None;self.visible=[];self.sessions=[]
        self.table_projection=None;self.session_projection=()
        self.loot_row=None
        grid=getattr(self,'grid',None)
        if grid is not None:
            if grid.icons is not None:grid.icons.cache.clear()
            grid.photos=[];grid.tiles=();grid.drawn=False
        if hasattr(self,'loot_pages'):self.loot_pages.invalidate()
        self.loot_view_key=None

    def reflow_filters(self,width):
        cell_width=max(cell.winfo_reqwidth() for cell in self.filter_cells)+6
        columns=fit_columns(width,cell_width,3)
        if columns==self.filter_columns:return
        self.filter_columns=columns
        for i in range(3):
            self.filter_frame.columnconfigure(i,weight=1 if i<columns else 0,
                                              uniform='target_filters' if i<columns else '')
        for i,cell in enumerate(self.filter_cells):
            cell.grid_configure(row=i//columns,column=i%columns)

    def clear_search(self):
        # Preserve session scope, grouping, attribution and sort preferences.
        for variable in self.filters:
            if variable.get():variable.set('')
        self.render()

    def schedule_filter(self,*_):
        self.cancel_job('filter_job')
        self.filter_job=self.win.after(120,self.render)

    def schedule_loot(self,*_):
        self.cancel_job('loot_job')
        self.loot_job=self.win.after(120,self.reset_loot_page)

    def use_selected(self):
        ids=self.history.selected_records()
        if not ids:
            messagebox.showinfo('Target history','Select one or more session records in History first.',parent=self.win);return
        self.refresh(ids=tuple(ids),change_scope=True)

    def use_all(self):
        self.refresh(ids=None,change_scope=True)

    def refresh(self,*,ids=None,change_scope=False):
        try:
            if self.history.app.session_id and not self.history.app.save_session():return
            scope=ids if change_scope else self.scope_ids
            report=self.archive.target_history(scope)
            coverage=association_coverage(report['rows'])
        except Exception as exc:
            messagebox.showerror('Target history',str(exc),parent=self.win);return
        self.scope_ids=scope
        self.report=report;self.coverage=coverage
        self.coverage_label.set('Session scope (before filters) · '+association_text(coverage['total']))
        self.grid.reload_icons()
        if hasattr(self,'loot_pages'):self.loot_pages.invalidate()
        self.render()

    def render(self,*_):
        self.cancel_job('filter_job')
        if self.report is None:return
        character,target,item=(v.get() for v in self.filters)
        source=self.report['rows']
        combined=getattr(self,'by_monster',None)
        if combined is not None and combined.get():
            # Character selection precedes aggregation. Monster/item search
            # follows it, so a matching item never removes another
            # character's contribution to the selected monster.
            matching=filter_targets(source,character=character)
            self.monster_coverage=association_coverage(matching)['total']
            rows=filter_targets(monster_rollup(matching),target=target,item=item,include_unattributed=self.include.get())
        else:
            self.monster_coverage=None
            rows=filter_targets(source,character,target,item,include_unattributed=self.include.get())
        selected=self.tree.selection()
        previous=None
        if selected and selected[0].isdigit() and int(selected[0])<len(self.visible):
            previous=target_row_key(self.visible[int(selected[0])])
        rows=sort_targets(rows,self.sort_column,self.sort_descending)
        projection=table_projection(rows)
        self.visible=rows
        if projection!=self.table_projection:
            self.tree.delete(*self.tree.get_children())
            for i,(_,values) in enumerate(projection):
                self.tree.insert('','end',iid=str(i),values=values)
            self.table_projection=projection
            if previous is not None:
                for i,(key,_) in enumerate(projection):
                    if key==previous:
                        self.tree.selection_set(str(i));self.tree.focus(str(i));self.tree.see(str(i))
                        break
        totals=visible_totals(rows)
        report=self.report
        scope='All history' if self.scope_ids is None else 'Selected sessions'
        self.status.set(f"{scope} · {len(rows):,} rows · {report['sessions']:,} original sessions · {report['legacy_sessions']:,} without target capture · {report['saturated_sessions']:,} timeline limits reached. Matching rows: {totals['kills']:,} est. kills · {totals['xp']:,} XP · {totals['sp']:,} SP · {totals['adena']:,} Adena. Live target capture is not enabled.")
        self.show_detail()

    def refresh_sort_headers(self):
        for column,title,_ in TARGET_COLUMNS:
            arrow=(' ▼' if self.sort_descending else ' ▲') if column==self.sort_column else ''
            self.tree.heading(column,text=title+arrow)

    def sort_by(self,column):
        if self.sort_column==column:self.sort_descending=not self.sort_descending
        else:self.sort_column=column;self.sort_descending=column not in ('character','target')
        self.refresh_sort_headers()
        self.render()

    def show_detail(self,*_):
        selection=self.tree.selection()
        if not selection:
            self.update_sessions(None)
            self.detail.set('Select a monster or unattributed row.' if self.visible else
                            'No matching monster history. Clear search, check the session scope or include unattributed rewards.');self.yield_summary.set('');self.loot_summary.set('')
            self.character_coverage.set('')
            self.loot_row=None;self.loot_key=None;self.loot_page=0;self.render_loot();return
        index=int(selection[0])
        if not 0<=index<len(self.visible):return
        row=self.visible[index]
        description=f"{row['character']} · {row['target'] or 'Unattributed'} · {row['observations']:,} confirmed target intervals · {row['reward_events']:,} personal reward events"
        if row['target'] is None:
            reasons=row['unattributed_reasons']
            if reasons:
                description+=" · "+'; '.join(f"{REASON_LABELS[k]}: {n:,}" for k,n in reasons.most_common())
        self.detail.set(description)
        if row['character_key']==('monster_scope','all'):
            counts=self.monster_coverage
            self.character_coverage.set(f"{len(row['character_groups']):,} contributing character groups · Matching characters before monster/item filters · "+association_text(counts))
        else:
            counts=self.coverage['characters'][row['character_key']]
            self.character_coverage.set('Character group in session scope · '+association_text(counts))
        metrics=comparison_metrics(row)
        if row['target'] is None:self.yield_summary.set('Unattributed rewards have no enemy-specific yield.')
        else:self.yield_summary.set(
            f"Mean recorded XP: {comparison_text(metrics['xp'])} ({row['xp_samples']:,}/{row['kills']:,} reads) · "
            f"Mean recorded SP: {comparison_text(metrics['sp'])} ({row['sp_samples']:,}/{row['kills']:,} reads) · "
            f"Associated Adena / est. kill: {comparison_text(metrics['adena'])}")
        item_count,top=loot_overview(row)
        if top:
            name,qty,rate=top
            self.loot_summary.set(f"{item_count:,} distinct items · Most units: {name} × {qty:,}"+
                                  (f" ({comparison_text(rate)} / est. kill)" if rate is not None else ''))
        else:self.loot_summary.set('')
        self.update_sessions(row)
        key=target_row_key(row)
        if key!=self.loot_key:self.loot_page=0
        self.loot_key=key;self.loot_row=row
        self.render_loot()

    def update_sessions(self,row):
        key=target_row_key(row) if row is not None else None
        projection=session_projection(row,self.report['session_labels'])
        if key==self.session_row_key and projection==self.session_projection:return
        selected=self.session_list.curselection()
        previous=self.sessions[selected[0]] if key==self.session_row_key and selected and selected[0]<len(self.sessions) else None
        self.session_list.delete(0,'end')
        self.sessions=[identity for identity,_ in projection]
        for _,label in projection:self.session_list.insert('end',label)
        if previous in self.sessions:
            index=self.sessions.index(previous)
            self.session_list.selection_set(index);self.session_list.see(index)
        self.session_projection=projection;self.session_row_key=key
        self.sync_session_action()

    def install_icon_pack(self):
        if self.icon_import_result is not None:return
        path=filedialog.askopenfilename(parent=self.win,title='Choose icon pack ZIP (with adjacent .sha256 file)',
                                        filetypes=[('Icon pack ZIP','*.zip')])
        if not path or not self.win.winfo_exists():return
        import queue,threading
        from icon_pack import install_icon_pack
        results=queue.Queue(maxsize=1)
        self.icon_import_result=results
        root=self.grid.icons.root
        self.icon_import_button.configure(state='disabled')
        def work():
            try:results.put((True,install_icon_pack(path,root)))
            except Exception as exc:results.put((False,str(exc)))
        threading.Thread(target=work,name='icon-pack-install',daemon=True).start()
        self.icon_import_job=self.win.after(100,self.poll_icon_install)

    def poll_icon_install(self):
        import queue
        self.icon_import_job=None
        try:ok,result=self.icon_import_result.get_nowait()
        except queue.Empty:
            self.icon_import_job=self.win.after(100,self.poll_icon_install);return
        self.icon_import_result=None
        self.icon_import_button.configure(state='normal')
        if ok:
            self.grid.reload_icons();self.render_loot()
            messagebox.showinfo('Item artwork',f"Installed {result['mapped_names']:,} item mappings and {result['unique_images']:,} unique icons.",parent=self.win)
        else:messagebox.showerror('Item artwork',result,parent=self.win)

    def resize_inventory(self,window,width):
        self.loot_canvas.itemconfigure(window,width=width)
        self.grid.reflow(width,6 if self.compact_loot.get() else 3)

    def change_loot_layout(self):
        compact=self.compact_loot.get()
        self.grid.set_compact(compact,inventory_columns(self.loot_canvas.winfo_width(),compact,6 if compact else 3))
        self.render_loot()
        self.loot_canvas.yview_moveto(0)

    def reset_loot_page(self,*_):
        self.cancel_job('loot_job')
        self.loot_page=0
        self.render_loot()

    def move_loot_page(self,delta):
        self.loot_page+=delta
        self.render_loot()

    def render_loot(self):
        self.cancel_job('loot_job')
        row=self.loot_row
        if not hasattr(self,'loot_pages'):self.loot_pages=LootPageCache()
        query=self.loot_query.get();order=self.loot_order.get()
        data=self.loot_pages.get(row['loot'] if row else {},query,order,self.loot_page)
        self.loot_page=data['page']
        self.loot_page_label.set(f"{data['matching']:,} items · {data['page']+1}/{data['pages']}")
        self.loot_previous.configure(state='normal' if data['page']>0 else 'disabled')
        self.loot_next.configure(state='normal' if data['page']+1<data['pages'] else 'disabled')
        kills=row['kills'] if row and row['target'] is not None else None
        # Reset scroll only when navigating to a different logical page.
        # Refreshing an unchanged selection or assigning artwork must not
        # jump the user's view back to the top.
        key=(self.loot_key,query.strip().casefold(),order,data['page'])
        self.grid.update_page(data['tiles'],kills=kills)
        if key!=getattr(self,'loot_view_key',None):
            self.loot_canvas.yview_moveto(0)
        self.loot_view_key=key

    def assign_icon(self,name):
        # Bind the actual displayed item, not the filtered index or guessed ID.
        if self.loot_row is None or name not in self.loot_row['loot']:return
        from PIL import Image
        path=filedialog.askopenfilename(parent=self.win,title=f'Choose artwork for {name}',
                                        filetypes=[('PNG artwork','*.png')])
        if not path:return
        try:
            if not self.win.winfo_exists():return
            if self.loot_row is None or name not in self.loot_row['loot']:return
            import_item_icon(self.grid.icons.root,name,path)
            self.grid.reload_icons()
            self.render_loot()
        except (OSError,ValueError,RuntimeError,Image.DecompressionBombError) as exc:
            messagebox.showerror('Item artwork',str(exc),parent=self.win)

    def remove_icon(self,name):
        if self.loot_row is None or name not in self.loot_row['loot']:return
        if not messagebox.askyesno('Item artwork',f'Remove the local artwork assignment for {name}? Item quantities and PNG files will be kept.',parent=self.win):return
        try:
            if not self.win.winfo_exists() or self.loot_row is None or name not in self.loot_row['loot']:return
            if remove_item_icon(self.grid.icons.root,name):
                self.grid.reload_icons();self.render_loot()
        except (OSError,ValueError,RuntimeError) as exc:
            messagebox.showerror('Item artwork',str(exc),parent=self.win)

    def selected_session(self):
        selected=self.session_list.curselection()
        if selected and 0<=selected[0]<len(self.sessions):return self.sessions[selected[0]]
        return None

    def sync_session_action(self,*_):
        self.locate_button.configure(state='normal' if self.selected_session() is not None else 'disabled')

    def locate_session_event(self,event):
        self.locate_session()
        return 'break'

    def locate_pointer_session(self,event):
        if self.sessions:
            index=self.session_list.nearest(event.y)
            bounds=self.session_list.bbox(index)
            if bounds and bounds[1]<=event.y<bounds[1]+bounds[3]:
                self.session_list.selection_clear(0,'end')
                self.session_list.selection_set(index)
                self.sync_session_action()
                self.locate_session()
        return 'break'

    def locate_session(self,*_):
        session=self.selected_session()
        if session is None:return
        if self.history.app.update_busy or self.history.app.selecting:return
        self.history.clear_filters()
        self.history.refresh(select=[session])
        if getattr(self,'embedded',False):self.history.app.navigate('history')
        self.history.win.winfo_toplevel().lift()
