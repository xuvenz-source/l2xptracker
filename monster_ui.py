"""Monster library and bulk kill identification review."""
import tkinter as tk
from tkinter import ttk,messagebox
from copy import deepcopy
from monster_library import expected,counts,assign,learn,learning_signature,activate_learned_signature,save,reward,suggestions
from scroll_ui import table_scroll
from workspace_widgets import PageHeader,wrapped_label

class MonsterLibraryWindow:
    def __init__(self,app,parent=None):
        self.app=app;self.embedded=parent is not None;self.win=parent if self.embedded else tk.Toplevel(app.root)
        if not self.embedded:self.win.title('Monster Library');self.win.geometry('850x570');self.win.minsize(650,420)
        self.full=tk.BooleanVar(value=app.monster_library['full_solo'])
        self.party_match=tk.BooleanVar(value=app.monster_library.get('party_matching',False))
        self.status=tk.StringVar()
        PageHeader(self.win,'Monster library','Inspect saved profiles and manage your active farming roster.',padding=(8,0)).pack(fill='x',pady=(0,6))
        # Allocate essential controls before the expanding table, which must
        # yield space on short windows rather than clipping the action buttons.
        row=ttk.Frame(self.win,style='Page.Toolbar.TFrame',padding=(6,4));row.pack(fill='x',padx=8)
        self.apply_button=ttk.Button(row,text='Apply changes',style='Primary.TButton',command=self.apply)
        self.apply_button.pack(side='left')
        ttk.Button(row,text='Import monster…',command=self.import_new).pack(side='left',padx=(8,4))
        self.edit_button=ttk.Button(row,text='Edit selected…',command=self.edit)
        self.edit_button.pack(side='left',padx=4)
        ttk.Button(row,text='Review kills…',command=app.open_monster_reviews,style='Compact.TButton').pack(side='left',padx=4)
        filters=ttk.Frame(self.win,padding=(8,3));filters.pack(fill='x')
        self.search=tk.StringVar(master=self.win)
        ttk.Label(filters,text='Find:').pack(side='left')
        ttk.Entry(filters,textvariable=self.search,width=12).pack(side='left',fill='x',expand=True,padx=4)
        roster_button=ttk.Menubutton(filters,text='Farming roster')
        self.roster_menu=tk.Menu(roster_button,tearoff=False)
        self.roster_menu.add_command(label='Add selected to active roster',command=lambda:self.change_active(True))
        self.roster_menu.add_command(label='Remove selected from active roster',command=lambda:self.change_active(False))
        roster_button.configure(menu=self.roster_menu);roster_button.pack(side='left',padx=2)
        self.search.trace_add('write',lambda *_:self.render_profiles())
        panel=ttk.Frame(self.win,padding=8)
        self.tree=ttk.Treeview(panel,columns=('name','base','expected','targets','state'),show='headings',selectmode='extended',height=6)
        for k,title,w in [('name','Monster',220),('base','Base XP / SP',135),('expected','Predicted reward',145),('targets','Drops',75),('state','Status',105)]:
            self.tree.heading(k,text=title);self.tree.column(k,width=w)
        table_scroll(panel,self.tree)
        card=ttk.Frame(self.win,style='Card.TFrame',padding=10);card.pack(side='bottom',fill='x',padx=8,pady=(0,6))
        self.detail_name=tk.StringVar(value='Select a monster');self.detail_stats=tk.StringVar(value='Saved profile details')
        ttk.Label(card,textvariable=self.detail_name,style='Gold.CardTitle.TLabel').pack(anchor='w')
        wrapped_label(card,textvariable=self.detail_stats,style='CardBody.TLabel',limit=700).pack(fill='x',pady=(3,0))
        self.tree.bind('<<TreeviewSelect>>',self.show_profile)
        self.tree.bind('<Double-1>',lambda e:self.edit() if self.tree.identify_row(e.y) else None)
        ttk.Checkbutton(self.win,text='Enable exact reward matching: solo, full stamina, normal rewards',variable=self.full,command=self.render_profiles).pack(anchor='w',padx=10)
        ttk.Checkbutton(self.win,text='Use learned party signatures (same configured roster and player level)',variable=self.party_match,command=self.render_profiles).pack(anchor='w',padx=10)
        default_row=ttk.Frame(self.win,padding=8);default_row.pack(fill='x')
        ttk.Label(default_row,text='Default monster for kills:').pack(side='left')
        self.default_choice=ttk.Combobox(default_row,state='readonly',width=30);self.default_choice.pack(side='left',padx=6)
        self.default_choice.bind('<<ComboboxSelected>>',lambda e:self.render_profiles())
        self.reduced_mode=tk.BooleanVar(master=self.win,value=False)
        self.reduced_button=ttk.Checkbutton(default_row,text='Reduced rewards',variable=self.reduced_mode,command=self.change_reward_mode)
        self.reduced_button.pack(side='right')
        wrapped_label(self.win,text='Default handles unmatched kills. Reduced rewards disables signature matching and learning, not actual reward tracking.',limit=620).pack(fill='x',padx=8,pady=(0,3))
        ttk.Label(self.win,textvariable=self.status,padding=(8,4)).pack(side='bottom',anchor='w')
        panel.pack(fill='both',expand=True)
        app.appearance.restyle(self.win);self.refresh()
    def sync_reward_mode(self):
        self.reduced_mode.set(self.app.reduced_reward_mode() is True)
        self.reduced_button.configure(state='disabled' if self.app.pending and not self.app.running else 'normal')
    def change_reward_mode(self):
        self.app.set_reduced_reward_mode(bool(self.reduced_mode.get()))
        self.sync_reward_mode()
        self.status.set(('Reduced-reward mode' if self.reduced_mode.get() else 'Normal-reward mode')+' for '+('this session' if self.app.running else 'next session')+'. Actual rewards unchanged.')
    def refresh(self):
        self.sync_reward_mode()
        lib=self.app.monster_library
        self.draft_active=list(lib['active'])
        self.full.set(lib['full_solo']);self.party_match.set(lib.get('party_matching',False))
        self.default_ids=[None,*lib['profiles']]
        self.default_choice['values']=['No default',*[lib['profiles'][k]['drop']['monster'] for k in self.default_ids[1:]]]
        self.default_choice.current(self.default_ids.index(lib.get('default')) if lib.get('default') in self.default_ids else 0)
        self.render_profiles()

    def selected_default(self):
        i=self.default_choice.current()
        return self.default_ids[i] if 0<=i<len(self.default_ids) else None

    def render_profiles(self):
        lib=self.app.monster_library;level=self.app.monster_level()
        selected=self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        words=self.search.get().casefold().split()
        default=self.selected_default()
        for k,p in lib['profiles'].items():
            if not all(w in p['drop']['monster'].casefold() for w in words):continue
            pair=expected(p,level)
            self.tree.insert('','end',iid=k,values=(p['drop']['monster'],f"{p['xp']} / {p['sp']}" if p['xp'] is not None else 'Not verified',f'{pair[0]} / {pair[1]}' if pair else '—',len(p['drop']['selected']),'Default' if k==default else 'Active' if k in self.draft_active else 'Saved'))
        self.tree.selection_set([k for k in selected if self.tree.exists(k)])
        self.status.set(f'{len(self.tree.get_children())}/{len(lib["profiles"])} profiles · {len(set(self.draft_active)|({default} if default else set()))} active · Lv. {level or "unknown"}'+(' · Unsaved changes' if self.dirty() else ''))
        self.show_profile()

    def dirty(self):
        lib=self.app.monster_library
        default=self.selected_default()
        active=set(self.draft_active)|({default} if default else set())
        return (active!=set(lib['active']) or default!=lib.get('default') or bool(self.full.get())!=lib['full_solo'] or bool(self.party_match.get())!=lib.get('party_matching',False))

    def change_active(self,add):
        selected=self.tree.selection()
        if not selected:return
        default=self.selected_default()
        if add:
            self.draft_active=list(dict.fromkeys([*self.draft_active,*selected]))
        else:
            self.draft_active=[k for k in self.draft_active if k not in selected or k==default]
        self.render_profiles()
        if not add and default in selected:self.status.set(self.status.get()+' · Change default before removing it')

    def confirm_discard(self):
        return not self.dirty() or messagebox.askyesno('Unsaved roster changes','Discard unapplied roster changes? Apply changes first to keep them.',parent=self.win)

    def show_profile(self,*_):
        ids=self.tree.selection();lib=self.app.monster_library
        if hasattr(self,'edit_button'):
            self.edit_button.configure(state='normal' if len(ids)==1 else 'disabled')
            for index in (0,1):self.roster_menu.entryconfigure(index,state='normal' if ids else 'disabled')
        if len(ids)!=1 or ids[0] not in lib['profiles']:
            self.detail_name.set('Select a monster' if not ids else f'{len(ids)} monsters selected');self.detail_stats.set('Select one profile to see base rewards and desired drops.');return
        p=lib['profiles'][ids[0]];d=p['drop'];self.detail_name.set(d['monster'])
        targets=[d['rows'][i]['name'] for i in d['selected'] if 0<=i<len(d['rows'])]
        saved=[x for x in lib['learned'] if x['id']==p['id']]
        party_saved=[x for x in lib.get('party_learned',[]) if x['id']==p['id']]
        signatures=', '.join(f"Lv.{x['level']}: {x['xp']:,} XP / {x['sp']:,} SP" for x in saved[-3:])
        self.detail_stats.set(f"Base XP: {p['xp'] if p['xp'] is not None else '—'}   ·   Base SP: {p['sp'] if p['sp'] is not None else '—'}   ·   Desired: "+(', '.join(targets) or 'None')+f"\nLearned solo: {len(saved)} · Party: {len(party_saved)}"+(' · '+signatures if signatures else ''))
    def apply(self):
        if not self.dirty():
            self.status.set('No roster changes to apply.');return
        lib=deepcopy(self.app.monster_library);lib['active']=list(self.draft_active);lib['full_solo']=bool(self.full.get());lib['party_matching']=bool(self.party_match.get())
        idx=self.default_choice.current();lib['default']=self.default_ids[idx] if idx>=0 else None
        if lib['default'] and lib['default'] not in lib['active']:lib['active'].append(lib['default'])
        try:self.app.set_monster_library(lib)
        except OSError as e:messagebox.showerror('Monster Library',str(e),parent=self.win);return
        self.refresh()
        self.status.set(self.status.get()+' · Changes applied')
    def import_new(self):
        if not self.confirm_discard():return
        self.refresh()
        if not self.embedded:self.win.destroy()
        self.app.capture_drop_window()
    def edit(self):
        ids=self.tree.selection()
        if len(ids)!=1:messagebox.showinfo('Monster Library','Select one monster to edit.',parent=self.win);return
        if not self.confirm_discard():return
        self.refresh()
        if not self.embedded:self.win.destroy()
        self.app.edit_monster(ids[0])

class KillReviewWindow:
    def __init__(self,app,parent=None):
        self.app=app;self.session=app.session_id;self.embedded=parent is not None;self.win=parent if self.embedded else tk.Toplevel(app.root)
        if not self.embedded:self.win.title('Monster identification reviews');self.win.geometry('880x580');self.win.minsize(650,420)
        else:ttk.Button(self.win,text='← OCR reviews',command=app.open_reviews,style='Compact.TButton').pack(anchor='w',padx=8)
        self.all=tk.BooleanVar(value=False);self.learn=tk.BooleanVar(value=False);self.status=tk.StringVar()
        ttk.Label(self.win,text='Monster identification',style='Title.TLabel',padding=10).pack(anchor='w')
        ttk.Label(self.win,text='XP/SP is already counted. Select one or multiple kills and assign a monster. Shared damage: leave learning unchecked.',wraplength=820,padding=8).pack(anchor='w')
        row=ttk.Frame(self.win,padding=8);row.pack(fill='x')
        ttk.Checkbutton(row,text='Include identified kills (correct mistakes)',variable=self.all,command=self.refresh).pack(side='left')
        ttk.Button(row,text='Refresh',command=self.refresh).pack(side='left',padx=6)
        ttk.Button(row,text='Select matching rewards',command=self.matching).pack(side='left')
        ttk.Button(row,text='Correct XP / SP…',command=self.correct_reward).pack(side='left',padx=5)
        panel=ttk.Frame(self.win,padding=8)
        self.tree=ttk.Treeview(panel,columns=('time','xp','sp','level','status','suggestions'),show='headings',selectmode='extended',height=6)
        for k,title,w in [('time','Captured',175),('xp','XP',75),('sp','SP',60),('level','Level',55),('status','Identification',170),('suggestions','Possible matches',210)]:
            self.tree.heading(k,text=title);self.tree.column(k,width=w)
        table_scroll(panel,self.tree)
        row=ttk.Frame(self.win,padding=8);row.pack(fill='x')
        ttk.Label(row,text='Assign to:').pack(side='left');self.choice=ttk.Combobox(row,state='readonly',width=32);self.choice.pack(side='left',padx=5)
        ttk.Button(row,text='Assign selected',style='Primary.TButton',command=self.apply).pack(side='left')
        ttk.Button(row,text='Mark unknown',command=lambda:self.apply(True)).pack(side='left',padx=5)
        ttk.Button(self.win,text='Assign all unassigned to current default…',command=self.apply_default).pack(anchor='w',padx=8)
        ttk.Checkbutton(self.win,text='Remember and use reward signature (normal solo or recorded party)',variable=self.learn).pack(anchor='w',padx=8)
        ttk.Label(self.win,text='Requires a known capture-time level and identical complete XP/SP. Confirming enables matching for future kills and adds the monster to the active roster. Not for shared damage.',wraplength=600,padding=(8,3)).pack(anchor='w')
        ttk.Label(self.win,textvariable=self.status,padding=8,wraplength=600).pack(anchor='w')
        panel.pack(fill='both',expand=True)
        app.appearance.restyle(self.win);self.refresh()
    def valid(self):
        if self.session!=self.app.session_id:
            self.status.set('Session changed. Open monster reviews again.');return False
        return True
    def refresh(self):
        if not self.valid():return
        a=self.app;self.tree.delete(*self.tree.get_children())
        self.profiles=list(a.monster_library['profiles'].values());self.choice['values']=[p['drop']['monster'] for p in self.profiles]
        default=a.monster_library.get('default');idx=next((i for i,p in enumerate(self.profiles) if p['id']==default),-1)
        if idx>=0:self.choice.current(idx)
        else:self.choice.set('')
        for i,e in enumerate(a.events):
            if not reward(e):continue
            r=a.monster_kills.get(str(i),{})
            if r.get('id') and not self.all.get():continue
            ctx=r.get('context',{});matches=suggestions(e,ctx)
            self.tree.insert('','end',iid=str(i),values=(e[0],e[4] if e[4] is not None else '?',e[5] if e[5] is not None else '?',ctx.get('level') or '?',(r['name']+' (default)' if r.get('method')=='default' else r.get('name')) or r.get('method','unknown'),', '.join(matches)))
        self.status.set(f'{len(self.tree.get_children())} displayed kills. Reduced-share suggestions are approximate. Marked reduced rewards cannot be learned. XP/SP totals are unchanged.')
    def mutation_available(self):
        if not self.valid():return False
        if getattr(self.app,'update_busy',False) or getattr(self.app,'reset_request',None) is not None:
            self.status.set('Session is changing. Refresh monster reviews before trying again.')
            return False
        return True
    def review_snapshot(self,ids):
        a=self.app
        return {i:(tuple(a.events[i]),deepcopy(a.monster_kills.get(str(i)))) for i in ids}
    def confirmation_current(self,snapshot,profile):
        """Revalidate only the confirmed rows; unrelated appended kills are safe."""
        if not self.mutation_available():return False
        a=self.app
        if (profile!=a.monster_library['profiles'].get(profile['id']) or
                any(i>=len(a.events) or tuple(a.events[i])!=event or a.monster_kills.get(str(i))!=record
                    for i,(event,record) in snapshot.items())):
            self.status.set('Selected rewards or monster profile changed. Refresh and confirm again.')
            return False
        return True
    def apply_default(self):
        if not self.mutation_available():return
        a=self.app;lib=a.monster_library;p=lib['profiles'].get(lib.get('default'))
        if not p:self.status.set('Set a default in Monster Library first.');return
        ids=[i for i,e in enumerate(a.events) if reward(e) and not a.monster_kills.get(str(i),{}).get('id') and a.monster_kills.get(str(i),{}).get('method')!='manual_unknown']
        if not ids:self.status.set('No unassigned kills.');return
        snapshot=self.review_snapshot(ids);p=deepcopy(p)
        if not messagebox.askyesno('Assign unassigned kills',f"Assign {len(ids)} unassigned kills in this session to {p['drop']['monster']}? Only do this if these kills were of that monster.",parent=self.win):return
        if not self.confirmation_current(snapshot,p):return
        if a.monster_library.get('default')!=p['id']:
            self.status.set('Default monster changed. Refresh and confirm again.');return
        records=deepcopy(a.monster_kills);assign(records,a.events,ids,p)
        a.monster_kills=records;a.monster_counts_cache=None;a.update_drop_targets();a.save_session(quiet=True);self.refresh()
    def correct_reward(self):
        if not self.valid():return
        a=self.app
        if getattr(a,'update_busy',False) or getattr(a,'reset_request',None) is not None:return
        ids=self.tree.selection()
        if len(ids)!=1:self.status.set('Select exactly one reward to correct.');return
        index=int(ids[0])
        if not 0<=index<len(a.events):return
        old=tuple(a.events[index])
        if old[4] is None or old[5] is None:
            self.status.set('Resolve partial rewards in OCR reviews first.');return
        from tkinter import simpledialog
        from review import correct_counted_xp,numeric_field
        from history import totals_for
        value=simpledialog.askstring('Correct counted reward','Enter the verified XP / SP (for example 382 / 19). This replaces the recorded reward, not adds another kill.',initialvalue=f'{old[4]} / {old[5]}',parent=self.win)
        if value is None or not self.valid() or getattr(a,'update_busy',False) or getattr(a,'reset_request',None) is not None:return
        try:
            fields=value.split('/')
            if len(fields)!=2:raise ValueError('Enter XP / SP.')
            xp=numeric_field(fields[0],'XP');sp=numeric_field(fields[1],'SP',True)
            if not correct_counted_xp(a.events,a.reviews,a.monster_kills,index,old,xp,sp):return
        except ValueError as e:
            messagebox.showwarning('Reward correction',str(e),parent=self.win);return
        a.totals=totals_for(a.events)
        a.raw.append((old[0],'reward_corrected',f'Event {index}: {old[4]} XP / {old[5]} SP → {xp} XP / {sp} SP | original: {old[6]}'))
        if hasattr(a,'live_statistics'):a.live_statistics.invalidate()
        if hasattr(a,'live_monsters'):a.live_monsters.invalidate()
        a.party_cache=None;a.monster_counts_cache=None
        a.refresh_totals();a.update_drop_targets()
        saved=a.save_session()
        self.refresh()
        self.status.set(f'Reward corrected: {xp:,} XP / {sp:,} SP.'+(' Saved.' if saved else ' Save failed; retry before closing.')+' Previously learned signatures are not changed.')

    def matching(self):
        if not self.valid():return
        ids=self.tree.selection();events=self.app.events
        if not ids or not 0<=int(ids[0])<len(events):return
        e=events[int(ids[0])]
        self.tree.selection_set([i for i in self.tree.get_children() if 0<=int(i)<len(events) and events[int(i)][4:6]==e[4:6]])
    def apply(self,unknown=False):
        if not self.mutation_available():return
        ids=[int(i) for i in self.tree.selection()]
        if not ids:self.status.set('Select at least one kill first.');return
        index=self.choice.current()
        if not unknown and not 0<=index<len(self.profiles):self.status.set('Choose a monster first.');return
        p=None if unknown else deepcopy(self.profiles[index])
        a=self.app
        if any(not 0<=i<len(a.events) or not reward(a.events[i]) for i in ids):
            self.status.set('Selected kill no longer exists. Refresh monster reviews.');return
        snapshot=self.review_snapshot(ids)
        if p is not None and not self.confirmation_current(snapshot,p):return
        records=deepcopy(a.monster_kills);lib=deepcopy(a.monster_library)
        learned=None
        try:
            # For an unclassified capture, recover its recorded context, never
            # substitute the player's current level or party state.
            from monster_library import at_context,party_key
            for i in ids:
                if 0<=i<len(a.events) and str(i) not in records:
                    records[str(i)]=dict(context=at_context(getattr(a,'monster_contexts',[]),a.events[i][0]))
            assign(records,a.events,ids,p)
            if p and self.learn.get():
                # Recover old capture-time party membership only from the saved
                # party timeline, never the currently configured roster.
                for i in ids:
                    ctx=records[str(i)]['context']
                    if 'party' not in ctx and not ctx.get('solo',ctx.get('normal')):
                        periods=[period for period in getattr(a,'party_periods',[]) if period['at']<=a.events[i][0]]
                        if periods:
                            roster=party_key(periods[-1]['members'])
                            if roster:records[str(i)]['context']=dict(ctx,party=list(roster),solo=False)
                party=bool(party_key(records[str(ids[0])]['context'].get('party')))
                signature=learning_signature(records,ids,party)
                level,xp,sp=signature[:3]
                scope='party reward with '+', '.join(signature[3]) if party else 'normal full-stamina solo reward'
                matching='learned party matching' if party else 'exact solo matching (including predicted normal rewards)'
                if not messagebox.askyesno('Remember and use signature',f'Confirm {xp:,} XP / {sp:,} SP at player level {level} is a repeatable {scope}, not reduced stamina, shared damage or another modifier. Party rewards may change as member levels and proximity change.\n\nYes saves the signature, adds {p["drop"]["monster"]} to the active roster and enables {matching} across sessions. Use Monster Library to change these settings.',parent=self.win):return
                if not self.confirmation_current(snapshot,p):return
                # Modal confirmation may have processed newly captured rewards
                # or preference edits. Preserve those, applying only the
                # specifically confirmed capture-time assignments.
                current=deepcopy(a.monster_kills)
                current.update((str(i),records[str(i)]) for i in ids)
                records=current;lib=deepcopy(a.monster_library)
                learned=learn(lib,records,ids,p,party)
                activate_learned_signature(lib,learned)
                a.set_monster_library(lib)
        except (ValueError,OSError) as e:
            self.status.set(str(e));messagebox.showwarning('Monster identification',str(e),parent=self.win);return
        a.monster_kills=records;a.monster_counts_cache=None;a.update_drop_targets()
        saved=a.save_session(quiet=True)
        self.learn.set(False);self.refresh()
        note=f'Assigned {len(ids)} kills.'
        if learned:
            note+=f" Learned Lv.{learned['level']}: {learned['xp']:,} XP / {learned['sp']:,} SP."
            note+=' Saved and active for matching future rewards at this level.'
            if learned.get('party'):note+=' Same recorded party roster required.'
            note+=' Ambiguous matches still need review.'
        if not saved:note+=' Session save failed; retry saving.'
        self.status.set(note)
