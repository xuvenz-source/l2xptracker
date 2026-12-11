"""Independent, passive player status calibration and HUD settings."""
import tkinter as tk
from tkinter import ttk,messagebox
from decimal import Decimal,InvalidOperation,getcontext
import threading,time,queue
from datetime import datetime
from sp_forecast import parse_balance,reward_stats,project,kills_label
from PIL import Image,ImageTk
from vital_monitor import VitalMonitor
from character_identity import CharacterMonitor,clean_character,read_character
from status_read_cache import read_status_pair,status_context,STATUS_CACHE_SECONDS
from performance_stats import performance
from vitals import display_value
from leveling import Progress,load_status,save_status,binding_for,read_number,eta,XP,manual_values,xp_after
from hud_layout import WIDGETS,PRESETS,SIZES,clean,load,save,geometry
from hud import rate_text
from diagnostics import diagnostic
from experimental_tahoma import ENABLED as TAHOMA_EXPERIMENT,count as diagnostic_count

def set_changed(variable,value):
    """Avoid firing Tcl variable traces for unchanged display values."""
    if variable.get()!=value:variable.set(value)

class PlayerStatus:
    def __init__(self,app):
        self.app=app;self.config=load_status();self.progress=Progress();self.vital_monitor=VitalMonitor()
        self.character_monitor=CharacterMonitor();self.vital_monitor.character_observer=self.character_monitor.observe_frame
        self.vital_monitor.character_invalidator=self.character_monitor.invalidate
        self.character_summary=tk.StringVar(value='Character: not yet identified')
        self.results=queue.Queue();self.busy=False;self.generation=0;self.next_read=0;self.status_witness=None
        self.native_progress_feed=None;self.native_progress_active=False;self.status_source_epoch=0
        self.source=tk.StringVar(value='Calibrate player status or enter manually.')
        self.summary=tk.StringVar(value='Player progress: not calibrated')
        self.last_run=None;self.last_xp=0;self.last_binding=None;self.manual_anchor=None;self.manual_xp_cache=None
        self.calibration_results=queue.Queue();self.calibration_preview={};self.last_status_attempt=None;self.last_capture_issue=None
        self.percent_var=tk.DoubleVar(value=0)
        self.vital_summary=tk.StringVar(value='HP —  •  MP —')
        self.details=tk.StringVar(value='')
        self.sp_input=tk.StringVar(value='');self.sp_next=None;self.sp_cache=None
        self.sp_summary=tk.StringVar(value='Enter your current SP to estimate your balance at the next level.')
        self.sp_projection=tk.StringVar(value='Waiting for session rewards.')
        self.sp_context=tk.StringVar(value='Set the actual in-game balance before starting, or update it during a session.')
    def build_dashboard(self,parent,include_sp=True):
        panel=ttk.Frame(parent,style='Card.TFrame',padding=12);panel.pack(fill='x',pady=(0,8))
        ttk.Label(panel,text='Player progression',style='CardLabel.TLabel').pack(anchor='w')
        for variable,style in ((self.summary,'CardTitle.TLabel'),):
            label=ttk.Label(panel,textvariable=variable,style=style,wraplength=650);label.pack(fill='x',pady=(4,0))
            label.bind('<Configure>',lambda e,w=label:w.configure(wraplength=max(100,e.width-8)))
        ttk.Progressbar(panel,variable=self.percent_var,maximum=100).pack(fill='x',pady=(7,4))
        ttk.Label(panel,textvariable=self.vital_summary,style='CardBody.TLabel').pack(anchor='w',pady=(0,3))
        label=ttk.Label(panel,textvariable=self.details,style='CardBody.TLabel',wraplength=650);label.pack(fill='x')
        label.bind('<Configure>',lambda e,w=label:w.configure(wraplength=max(100,e.width-8)))
        if include_sp:self.build_sp(parent)
    def build_sp(self,parent):
        panel=ttk.LabelFrame(parent,text='Skill points (SP) — next level estimate',padding=8)
        panel.pack(fill='x',pady=(8,3))
        row=ttk.Frame(panel);row.pack(fill='x')
        ttk.Label(row,text='Current in-game SP:').pack(side='left')
        entry=ttk.Entry(row,textvariable=self.sp_input,width=16);entry.pack(side='left',padx=6)
        entry.bind('<Return>',lambda _:self.set_sp_balance())
        ttk.Button(row,text='Set SP balance',command=self.set_sp_balance).pack(side='left')
        ttk.Button(row,text='Clear balance',command=self.clear_sp_balance).pack(side='left',padx=6)
        ttk.Label(panel,textvariable=self.sp_summary,style='Section.TLabel',wraplength=820).pack(anchor='w',pady=(6,2))
        ttk.Label(panel,textvariable=self.sp_projection,wraplength=820).pack(anchor='w')
        ttk.Label(panel,textvariable=self.sp_context,style='Muted.TLabel',wraplength=820).pack(anchor='w',pady=(3,0))
    def begin_sp_session(self):
        # Never silently carry another character's balance into a fresh log.
        a=self.app
        a.sp_anchor=None if self.sp_next is None else dict(balance=self.sp_next,at='')
        a.sp_live=True;self.sp_next=None;self.sp_cache=None
        self.sp_input.set('' if a.sp_anchor is None else str(a.sp_anchor['balance']))
    def set_sp_balance(self):
        a=self.app
        try:value=parse_balance(self.sp_input.get())
        except ValueError as e:messagebox.showwarning('Skill points',str(e),parent=a.root);return
        if a.pending and not a.running:
            messagebox.showinfo('Skill points','Wait for buffered OCR to finish before setting the next session balance.',parent=a.root);return
        if a.running:
            # The entered balance already includes rewards received before
            # this moment. Late OCR or corrections use capture timestamps.
            a.sp_anchor=dict(balance=value,at=datetime.now().isoformat(timespec='microseconds'))
            self.sp_cache=None;a.save_session(quiet=True)
        else:self.sp_next=value
        self.sp_input.set(f'{value:,}')
    def clear_sp_balance(self):
        a=self.app
        self.sp_next=None;self.sp_input.set('')
        if a.running:
            a.sp_anchor=None;self.sp_cache=None;a.save_session(quiet=True)
    def update_sp(self,remaining,stale):
        a=self.app
        if self.sp_cache is None:
            self.sp_cache=reward_stats(a.events,getattr(a,'sp_anchor',None))
        r=self.sp_cache
        live=getattr(a,'sp_live',False)
        cap=self.progress.level is not None and self.progress.level>=self.config['cap']
        # Keep arithmetic and formatting identical, including Decimal
        # precision and rounding. The timer/ETA is not part of an SP forecast.
        ctx=getcontext()
        key=(tuple(r.items()),remaining,stale,live,cap,self.sp_next,a.running,
             ctx.prec,ctx.rounding,ctx.Emin,ctx.Emax,ctx.clamp,tuple(ctx.traps.items()))
        cached=getattr(self,'_sp_presentation',None)
        if cached is None or cached[0]!=key:
            avg='—' if r['average_sp'] is None else f"{r['average_sp']:,.2f}"
            balance='Not entered' if r['current'] is None else f"~{r['current']:,}"
            summary=f"Recorded session SP: {r['earned']:,}  •  Avg SP/kill: {avg}  •  Estimated current SP: {balance}"
            f=project(r,remaining,cap) if live else None
            if f is not None:
                suffix=' (last known XP %; stale)' if stale else ''
                total='Set current SP to see total' if f['total'] is None else f"Estimated SP at next level: {f['total']:,}"
                projection=f"~{f['kills']:,} kills remaining  •  Expected additional SP: {f['gain']:,}  •  {total}"+suffix
            else:
                projection='At configured level cap.' if cap and live else 'Next-level forecast needs verified level, XP % and paired session rewards.' if live else 'Start a new session for a live next-level forecast.'
            note=f"{r['sample']:,}/{r['kills']:,} recorded kills have paired XP/SP values. Uses the same farming mix; excludes partial rewards from the average."
            if r['unknown']:note+=f" {r['unknown']} unverified SP rewards after the balance entry."
            if self.sp_next is not None:note+=f" Next session balance set to {self.sp_next:,} SP."
            elif not a.running:note+=" Enter your actual SP for the next session."
            else:note+=" Update the balance after spending SP."
            widgets=(('KILLS LEFT',kills_label(r,remaining,cap,stale) if live else '—'),
                     ('SP GAINED',f"{r['earned']:,}"),
                     ('SP NEXT',f"{f['total']:,}"+('*' if stale else '') if f and f['total'] is not None else '—'))
            cached=self._sp_presentation=(key,summary,projection,note,widgets)
        _,summary,projection,note,widgets=cached
        # Reapply widgets because tick builds a fresh mapping. Preserve
        # set_changed checks so interrupted/external UI writes can recover.
        set_changed(self.sp_summary,summary)
        set_changed(self.sp_projection,projection)
        set_changed(self.sp_context,note)
        self.widgets['killsnext'],self.widgets['sp'],self.widgets['spnext']=widgets
    def save(self):
        try:save_status(self.config)
        except OSError as e:self.source.set('Could not save: '+str(e))
    def build(self,parent):
        ttk.Label(parent,text='Player status',style='Title.TLabel').pack(anchor='w')
        ttk.Label(parent,text='Chronicle 1 XP curve • offline • cap configurable',style='Muted.TLabel').pack(anchor='w',pady=(0,8))
        self.mode=tk.StringVar(value=self.config['mode']);self.cap=tk.StringVar(value=str(self.config['cap']));self.interval=tk.StringVar(value=str(self.config['interval']))
        row=ttk.Frame(parent);row.pack(fill='x')
        for label,var,values in [('Mode',self.mode,('auto','manual')),('Level cap',self.cap,tuple(str(i) for i in range(2,76))),('Read interval (s)',self.interval,('1','2','5','10'))]:
            ttk.Label(row,text=label).pack(side='left',padx=(0,5))
            cb=ttk.Combobox(row,textvariable=var,values=values,width=8,state='readonly');cb.pack(side='left',padx=(0,16));cb.bind('<<ComboboxSelected>>',self.change)
        ttk.Label(parent,text='Automatic capture uses the fixed character-status font, independently of chat size. Select the complete compact player frame and use Auto-fit player, or select the level badge and XP percentage separately.',wraplength=650).pack(anchor='w',pady=(16,6))
        self.regions=tk.StringVar();self.region_labels()
        row=ttk.Frame(parent);row.pack(fill='x')
        ttk.Button(row,text='Select player frame…',command=lambda:self.calibrate('frame'),style='Primary.TButton').pack(side='left',padx=(0,6))
        ttk.Button(row,text='Select level digits…',command=lambda:self.calibrate('level')).pack(side='left')
        ttk.Button(row,text='Select XP %…',command=lambda:self.calibrate('percent')).pack(side='left',padx=6)
        ttk.Button(parent,text='Select character name…',command=lambda:self.calibrate('name')).pack(anchor='w',pady=(5,0))
        ttk.Label(parent,textvariable=self.character_summary,style='Section.TLabel').pack(anchor='w',pady=(5,0))
        ttk.Label(parent,text='Select only the name in the bound player frame, including blank margins. Verified names organise new sessions; manual History destinations take precedence.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        ttk.Label(parent,textvariable=self.regions,style='Muted.TLabel').pack(anchor='w',pady=6)
        ttk.Label(parent,textvariable=self.vital_summary,style='Section.TLabel').pack(anchor='w')
        ttk.Label(parent,text='HP/MP uses the saved whole frame during an active session. A ~ value is an estimated bar percentage. Enable the independent HP/MP HUD in the main HUD settings.',wraplength=650,style='Muted.TLabel').pack(anchor='w',pady=(2,6))
        ttk.Separator(parent).pack(fill='x',pady=10)
        ttk.Label(parent,text='Manual calibration (switches to manual mode)',style='Section.TLabel').pack(anchor='w')
        row=ttk.Frame(parent);row.pack(fill='x',pady=6)
        self.level=tk.StringVar(value='');self.percent=tk.StringVar(value='')
        for name,var in [('Level',self.level),('XP %',self.percent)]:
            ttk.Label(row,text=name).pack(side='left',padx=4);ttk.Entry(row,textvariable=var,width=9).pack(side='left',padx=4)
        ttk.Button(row,text='Apply manual reading',command=self.manual).pack(side='left',padx=6)
        ttk.Label(parent,textvariable=self.source,wraplength=680).pack(anchor='w',pady=8)
        ttk.Label(parent,textvariable=self.summary,wraplength=680,style='Section.TLabel').pack(anchor='w')
    def preview_regions(self,shot):
        # Read the exact saved crops from the already captured game image,
        # without taking another screenshot or blocking the GUI.
        binding=self.config['binding'];regions=dict(self.config['regions'])
        if self.config.get('name_region'):regions['name']=dict(self.config['name_region'])
        self.calibration_preview={k:'checking…' for k in regions}
        if hasattr(self,'regions'):self.region_labels()
        def work():
            for kind,r in regions.items():
                x,y,w,h=(r[k] for k in ('left','top','width','height'))
                try:
                    crop=shot.crop((x,y,x+w,y+h))
                    if kind=='name':
                        import numpy as np
                        value=read_character(np.asarray(crop.convert('RGB')))
                    else:value=read_number(crop,kind)
                except Exception:value=None
                self.calibration_results.put((binding,kind,r,value))
        if regions:threading.Thread(target=work,daemon=True).start()
    def region_labels(self):
        fields=[k+': '+(self.calibration_preview.get(k,'selected') if k in self.config['regions'] else 'not selected') for k in ('level','percent')]
        if self.config.get('name_region'):fields.append('name: '+self.calibration_preview.get('name','selected'))
        self.regions.set('  |  '.join(fields))
    def change(self,*_):
        mode=self.mode.get()
        if mode!=self.config['mode']:
            self.progress.clear();self.generation+=1;self.manual_anchor=None;self.manual_xp_cache=None;self.next_read=0;self.last_capture_issue=None;self.status_witness=None
        self.config.update(mode=mode,cap=int(self.cap.get()),interval=int(self.interval.get()));self.save()
    def apply_manual_values(self,level,percent):
        a=self.app
        lv,pct=manual_values(level,percent,self.config['cap'])
        if a.pending and not a.running:raise ValueError('Wait for the finishing session before calibrating.')
        # The displayed game percentage already contains earlier rewards,
        # even if their OCR jobs or manual reviews finish later.
        self.manual_anchor=datetime.now().isoformat(timespec='microseconds') if a.running else None
        self.manual_xp_cache=None
        baseline=0 if self.manual_anchor is not None else a.totals['You','XP / SP']
        self.progress.clear();self.progress.manual(lv,pct,baseline)
        self.last_run=a.run_id;self.last_xp=baseline
        self.config['mode']='manual';self.mode.set('manual');self.generation+=1;self.status_witness=None
        self.level.set(str(lv));self.percent.set(format(pct,'f'));self.save()
        self.tick()
        a.record_monster_context()
    def manual(self):
        try:self.apply_manual_values(self.level.get(),self.percent.get())
        except (ValueError,InvalidOperation) as e:messagebox.showwarning('Player status',str(e),parent=self.app.root)
    def seed_auto_calibration(self,seed):
        """Use the verified saved crop, not a manual chat-XP anchor.

        Keep the capture's original age so an old editor screenshot is
        displayed as stale until live observations replace it.
        """
        self.progress.clear();self.manual_anchor=None;self.manual_xp_cache=None
        self.next_read=0;self.status_witness=None
        values=seed['values']
        self.last_capture_issue=None
        self.last_status_attempt=(values['level'],values['percent'])
        if hasattr(self,'mode'):self.mode.set('auto')
        try:lv,pct=manual_values(values['level'],values['percent'],self.config['cap'])
        except (ValueError,InvalidOperation):return False
        self.progress.level=lv;self.progress.percent=pct;self.progress.seen=seed['seen']
        return True
    def enable_auto(self):
        if self.config['mode']=='auto':return
        self.mode.set('auto');self.change()
        self.tick();self.app.record_monster_context()
    def open_quick_manual(self):
        a=self.app
        old=getattr(self,'quick_window',None)
        if old is not None and old.winfo_exists():old.lift();old.focus_force();return
        win=self.quick_window=tk.Toplevel(a.root);win.title('Set level / XP');win.attributes('-topmost',True);win.resizable(False,False)
        run_id=a.run_id
        panel=ttk.Frame(win,padding=12);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='Player progress',style='Title.TLabel').pack(anchor='w')
        ttk.Label(panel,text='Enter your current in-game values. Manual mode advances using recorded chat XP.',wraplength=310).pack(anchor='w',pady=(4,8))
        row=ttk.Frame(panel);row.pack(fill='x')
        level=tk.StringVar(master=win,value=str(self.progress.level) if self.progress.level is not None else '')
        percent=tk.StringVar(master=win,value=f'{self.progress.percent:.2f}' if self.progress.percent is not None else '')
        ttk.Label(row,text='Level').pack(side='left');entry=ttk.Entry(row,textvariable=level,width=6);entry.pack(side='left',padx=(5,12))
        ttk.Label(row,text='XP %').pack(side='left');ttk.Entry(row,textvariable=percent,width=10).pack(side='left',padx=5)
        error=tk.StringVar(master=win,value='')
        ttk.Label(panel,textvariable=error,wraplength=310).pack(anchor='w',pady=4)
        ttk.Label(panel,text='Stop killing briefly while entering the values. No session reset.',style='Muted.TLabel',wraplength=310).pack(anchor='w',pady=(0,6))
        def apply():
            if not a.running or a.run_id!=run_id:
                error.set('Session changed. Close and reopen the editor.');return
            try:self.apply_manual_values(level.get(),percent.get())
            except (ValueError,InvalidOperation) as e:error.set(str(e));return
            win.destroy()
        row=ttk.Frame(panel);row.pack(fill='x',pady=(4,0))
        ttk.Button(row,text='Cancel',command=win.destroy).pack(side='left')
        ttk.Button(row,text='Apply manual reading',style='Primary.TButton',command=apply).pack(side='right')
        win.bind('<Escape>',lambda e:win.destroy());win.bind('<Return>',lambda e:apply())
        a.appearance.restyle(win);win.update_idletasks()
        # Near the HUD pointer on the primary screen; native WM placement
        # remains the fallback on monitors with negative coordinates.
        x,y=a.root.winfo_pointerxy()
        if x>=0 and y>=0:
            x=max(0,min(x,win.winfo_screenwidth()-win.winfo_reqwidth()-12))
            y=max(0,min(y,win.winfo_screenheight()-win.winfo_reqheight()-40))
            win.geometry(f'+{x}+{y}')
        win.lift();win.focus_force();entry.focus_set();entry.selection_range(0,'end')
    def calibrate(self,kind):
        self.app.select(kind)
    def protected(self):
        if self.app.target and self.config['binding']==binding_for(self.app.target):return tuple(self.config['regions'].values())
        return ()
    def protected_all(self):
        # HUD placement asks frequently; evaluate one live target binding
        # for both progress and vital regions, without caching window state.
        target=self.app.target
        if not target or self.config['binding']!=binding_for(target):return ()
        regions=tuple(self.config['regions'].values())
        vitals=self.config.get('vitals')
        return (*regions,vitals['frame']) if vitals else regions
    def tick(self,finished=False):
        a=self.app;p=self.progress;now=time.monotonic();xp=a.totals['You','XP / SP'] if a.running or a.pending or finished else self.last_xp
        binding=binding_for(a.target) if a.target else None
        if self.config['mode']=='auto' and binding!=self.last_binding:
            p.clear();self.generation+=1;self.last_binding=binding;self.last_status_attempt=None;self.last_capture_issue=None;self.status_witness=None
        try:
            while True:
                binding,kind,region,value=self.calibration_results.get_nowait()
                current=self.config.get('name_region') if kind=='name' else self.config['regions'].get(kind)
                if binding==self.config['binding'] and current==region:
                    self.calibration_preview[kind]=('unreadable — reselect' if value is None else str(value)+('%' if kind=='percent' else ' (preview only)' if kind=='name' else ''))
                    self.region_labels()
        except queue.Empty:pass
        if self.config['mode']=='manual':
            if self.last_run!=a.run_id:
                p.rebase(self.last_xp,self.config['cap']);self.last_run=a.run_id;self.last_xp=0;self.manual_anchor=None;self.manual_xp_cache=None
            if a.running or a.pending or finished:
                if getattr(self,'manual_anchor',None) is not None:
                    if self.manual_xp_cache is None:self.manual_xp_cache=xp_after(a.events,self.manual_anchor)
                    xp=self.manual_xp_cache
                p.advance(xp,self.config['cap']);self.last_xp=xp
        native_policy=None
        if getattr(a,'session_native_chat',False) is True:
            from native_progress import NativeProgressFeed,native_progress_policy
            native_policy=native_progress_policy(a,self.config)
        native_mode=native_policy is not None
        if native_mode!=getattr(self,'native_progress_active',False):
            self.native_progress_active=native_mode
            self.status_source_epoch=getattr(self,'status_source_epoch',0)+1
            self.status_witness=None;p.candidate=None;self.next_read=0
            if getattr(self,'native_progress_feed',None) is not None:self.native_progress_feed.reset(p)
        if native_mode and getattr(self,'native_progress_feed',None) is None:
            self.native_progress_feed=NativeProgressFeed()
        try:
            while True:
                gen,level,percent,*outcome=self.results.get_nowait();self.busy=False
                if (gen==self.generation and self.config['mode']=='auto' and not native_mode
                        and (len(outcome)<6 or outcome[5]==getattr(self,'status_source_epoch',0))):
                    # The worker's final gate check is not sufficient: a
                    # session or capture policy may change before UI delivery.
                    if len(outcome)>4:
                        captured_context=outcome[4]
                        current=None
                        if a.running and not a.selecting and a.target:
                            paused,rev,focus=a.pause_gate.capture_policy()
                            if not paused:
                                current=status_context(self.generation,a.run_id,a.target,self.config['regions'],rev,focus,self.config['cap'])
                        if current!=captured_context:
                            self.status_witness=None
                            self.last_capture_issue='capture_invalidated'
                            if TAHOMA_EXPERIMENT:diagnostic_count('player_status_capture_invalidated')
                            continue
                    self.last_capture_issue=outcome[0] if outcome else None
                    if self.last_capture_issue:
                        self.status_witness=None
                        # An unavailable or invalidated capture is not an OCR failure.
                        if TAHOMA_EXPERIMENT:
                            diagnostic_count('player_status_'+self.last_capture_issue)
                            if self.last_capture_issue=='capture_unavailable' and len(outcome)>1 and outcome[1]:
                                diagnostic_count('player_status_interruption_'+outcome[1])
                        continue
                    witness=outcome[2] if len(outcome)>2 else None
                    reused=bool(outcome[3]) if len(outcome)>3 else False
                    if reused:
                        # A cached result cannot confirm a level change,
                        # a death or an outstanding unusual reading.
                        if (witness is None or witness is not getattr(self,'status_witness',None)
                                or p.candidate is not None or (p.level,p.percent)!=(level,percent)
                                or not 0<=now-witness.captured_at<STATUS_CACHE_SECONDS
                                or not a.running or a.selecting or not a.target):
                            self.status_witness=None;continue
                        paused,rev,focus=a.pause_gate.capture_policy()
                        if paused or witness.context!=status_context(self.generation,a.run_id,a.target,self.config['regions'],rev,focus,self.config['cap']):
                            self.status_witness=None;continue
                    self.last_status_attempt=(level,percent)
                    accepted=p.observe(level,percent,self.config['cap'])
                    self.status_witness=witness if accepted else None
                    if accepted and len(outcome)>3 and TAHOMA_EXPERIMENT:
                        diagnostic_count('player_status_exact_cache_hit' if reused else 'player_status_fresh_read')
                    if TAHOMA_EXPERIMENT:
                        if level is None and percent is None:reason='both_unreadable'
                        elif level is None:reason='level_unreadable'
                        elif percent is None:reason='percent_unreadable'
                        elif level>self.config['cap']:reason='outside_cap'
                        else:reason='confirmed' if accepted else 'awaiting_confirmation'
                        diagnostic_count('player_status_'+reason)
        except queue.Empty:pass
        if native_mode:
            result=self.native_progress_feed.consume(a,self.config,p,now,native_policy)
            if result is not None:
                level,percent,accepted=result
                self.last_status_attempt=(level,percent);self.last_capture_issue=None;self.status_witness=None
                if TAHOMA_EXPERIMENT:diagnostic_count('player_status_native_background_'+('confirmed' if accepted else 'awaiting_confirmation'))
        if not native_mode and self.config['mode']=='auto' and a.running and not a.pause_gate.snapshot()[0] and not a.selecting and not self.busy and now>=self.next_read and len(self.protected())==2:
            self.busy=True;self.next_read=now+self.config['interval'];target=a.target;regions=dict(self.config['regions']);gen=self.generation
            source_epoch=getattr(self,'status_source_epoch',0)
            gate=a.pause_gate;_,revision,focus_only=gate.capture_policy()
            context=status_context(gen,a.run_id,target,regions,revision,focus_only,self.config['cap'])
            prior=getattr(self,'status_witness',None)
            confirmed=(p.level,p.percent) if p.candidate is None and p.level is not None and p.percent is not None else None
            def work():
                level=percent=None;outcome=None;detail=None;witness=None;reused=False
                try:
                    with performance.timed('player_status_worker'):
                        import mss
                        from window_focus import Windows,capture_region,capture_interruption
                        api=Windows()
                        with mss.mss() as screen:
                            images={}
                            for k,r in regions.items():
                                rect,reason=capture_region(api,target,r,screen.monitors[0],pause_on_blur=focus_only)
                                if not rect:detail=capture_interruption(reason);break
                                shot=screen.grab(rect)
                                after,reason=capture_region(api,target,r,screen.monitors[0],pause_on_blur=focus_only)
                                if after!=rect:detail=capture_interruption(reason);break
                                images[k]=Image.frombytes('RGB',(rect['width'],rect['height']),shot.rgb)
                            if len(images)==2:
                                level,percent,witness,reused=read_status_pair(images,context,prior,confirmed,time.monotonic(),read_number)
                            else:outcome='capture_unavailable'
                except Exception:
                    outcome='capture_error'
                    diagnostic('Player status capture failed',exc_info=True)
                with gate.lock:
                    if not gate.accepts(revision):level=percent=None;outcome='capture_invalidated'
                self.results.put((gen,level,percent,outcome,detail,witness,reused,context,source_epoch))
            try:threading.Thread(target=work,daemon=True).start()
            except Exception:
                self.busy=False
                if TAHOMA_EXPERIMENT:diagnostic_count('player_status_worker_start_error')
                diagnostic('Player status worker startup failed',exc_info=True)
        stale=self.config['mode']=='auto' and (p.seen is None or now-p.seen>max(15,self.config['interval']*4)
                    or native_mode and not self.native_progress_feed.confirmed)
        label,remaining=eta(p.level,p.percent,a.totals['You','XP / SP'],a.active_seconds,self.config['cap']) if p.level is not None else ('—',None)
        flag='*' if stale and p.level is not None else ''
        self.widgets={'eta':('NEXT LVL',label+flag),'level':('LEVEL',str(p.level)+flag if p.level is not None else '—'),'progress':('EXP %',f'{p.percent:.2f}%'+flag if p.percent is not None else '—')}
        if self.config['mode']=='manual':source='Manual: chat XP estimate; recalibrate after death or character change.'
        elif len(self.protected())!=2:source='Automatic: select both level and XP regions for this game window.'
        elif native_mode:source=('Automatic: background native reading' if not stale else 'Automatic: waiting for confirmed background native reading.')
        elif stale and getattr(self,'last_capture_issue',None):source='Automatic: capture unavailable or interrupted; waiting for a fresh reading.'
        elif self.last_status_attempt is None:source='Automatic: waiting for a live status reading.'
        elif stale:
            lv,pct=self.last_status_attempt
            source='Automatic: '+('waiting for confirmation' if lv is not None and pct is not None and lv<=self.config['cap'] else 'unreadable or outside configured level cap')+' (level: '+(str(lv) if lv is not None else 'unreadable')+', XP: '+(str(pct)+'%' if pct is not None else 'unreadable')+').'
        else:source='Automatic: verified reading'
        if self.source.get()!=source:self.source.set(source)
        set_changed(self.summary,f'Level {p.level}{flag}  •  {p.percent:.2f}%  •  Next level: {label}{flag}  •  Remaining XP: {remaining:,}' if p.level is not None else 'Player progress: not calibrated')
        self.update_sp(remaining,stale)
        if hasattr(self,'vital_monitor'):
            native_covered=False
            if getattr(a,'session_native_chat',False) is True:
                from native_hud_vitals import native_vitals_covers_desktop
                native_covered=native_vitals_covers_desktop(a,self.config,now)
            if native_covered:
                values=self.vital_monitor.tick(a,self.config,self.generation,now,native_covered=True)
            else:values=self.vital_monitor.tick(a,self.config,self.generation,now)
            readings=self.vital_monitor.readings;native_bars=set()
            if getattr(a,'session_native_chat',False) is True:
                from native_hud_vitals import supplement_vitals
                values,readings,native_bars=supplement_vitals(a,self.config,now,values,readings)
            modes=getattr(a,'hud_config',{}).get('vital_modes',{})
            for k,(fraction,pair) in readings.items():
                # The monitor's text can include a provisional ~current/max.
                # Never convert a provisional candidate into a verified pair.
                text=values[k][1];exact,percent=text.split(' - ',1)
                mode=modes.get(k,'Both')
                self.widgets[k]=(k.upper(),exact if mode=='Value' else percent if mode=='Percent' else text)
                self.widgets[k+'_fill']=fraction
            summary='  •  '.join(label+' '+value+((' (native)' if readings[k][1] is not None else ' (native estimate)') if k in native_bars else '')
                                 for k,(label,value) in values.items())
            if self.vital_summary.get()!=summary:self.vital_summary.set(summary)
        if hasattr(self,'character_summary'):
            name=clean_character(getattr(a,'session_character',None))
            changed=getattr(a,'session_character_changed',False) is True
            text='Character: '+(name or ('waiting for verified reading' if self.config.get('name_region') else 'select character name area'))
            if changed:text+=' — different character detected; stop and start a new session.'
            set_changed(self.character_summary,text)
        set_changed(self.percent_var,float(p.percent) if p.percent is not None else 0)
        set_changed(self.details,f'XP in level: {round(XP[p.level-1]*p.percent/100):,} / {XP[p.level-1]:,}  |  XP/hr: {rate_text(a.totals["You","XP / SP"],a.active_seconds)}  |  {self.source.get()}' if p.level is not None else 'Configure level and XP regions in Settings → Player status.')
