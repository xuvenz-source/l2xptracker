"""Approved Prestige dashboard: live native widgets, no background artwork.

The original dashboard APIs remain available for other callers. All displayed
numbers derive from the tracker; no sample data is used in the application.
"""
import tkinter as tk
from tkinter import ttk
from history import rate
from decimal import Decimal,getcontext
from appearance import RateTrend
from prestige_art import MetricSigil,CardTrim
from workspace_widgets import wrapped_label

def set_text(var,value):
    if var.get()!=value:var.set(value)

def metric_key(*values):
    """Exact display arguments, including Decimal formatting policy."""
    ctx=getcontext()
    exact=tuple((type(v),v.as_tuple() if isinstance(v,Decimal) else v.hex() if isinstance(v,float) else v) for v in values)
    return (exact,ctx.prec,ctx.rounding,ctx.Emin,ctx.Emax,ctx.clamp,tuple(ctx.traps.items()))


def compact_number(n):
    # Full values are retained in the session panel.
    for factor,suffix in ((10**12,'T'),(10**9,'B'),(10**6,'M'),(1000,'K')):
        if abs(n)>=factor:return f'{n/factor:,.2f}'.rstrip('0').rstrip('.')+' '+suffix
    return f'{n:,}'

def personal_loot(totals):
    rows=[q for (who,item),q in totals.items() if who=='You' and item not in ('XP / SP','SP','Adena') and q>0]
    return sum(rows),len(rows)

def recent_loot(events,limit=4):
    out=[]
    # Bounded lookback avoids repeatedly scanning an entire long session.
    for _,kind,who,item,q,_,_ in reversed(events[-256:]):
        if kind not in ('item','adena') or q is None or q<=0:continue
        out.append((item if who=='You' else who+' · '+item,q))
        if len(out)==limit:break
    return out

class DashboardLootSnapshot:
    """Session-local derived loot values, refreshed on reward changes.

    The tracker explicitly invalidates after historical corrections. A new
    event/total source or changed event count also forces recomputation.
    Keep only four display rows, not a duplicate history.
    """
    def __init__(self):
        self.invalidate()

    def invalidate(self):
        self.events=None;self.totals=None;self.length=-1;self.value=None

    def get(self,totals,events):
        if self.events is not events or self.totals is not totals or self.length!=len(events):
            units,types=personal_loot(totals)
            rows=tuple(recent_loot(events))
            self.value=(units,types,rows)
            self.events=events;self.totals=totals;self.length=len(events)
        return self.value


class DashboardSummaryCache:
    """One exact formatted snapshot per summary; no report or event retention.

    The caller still sets the widget on every presentation, so a failed
    Tcl write can retry with the cached text. Recompute on any display
    input or Decimal policy change, including in-place report corrections.
    """
    def __init__(self):
        self._cost=None;self._loot=None

    def cost(self,report,adena,seconds):
        from consumable_costs import cost_summary
        key=metric_key(report['cost'],report['unpriced'],adena,seconds)
        if self._cost is None or self._cost[0]!=key:
            self._cost=(key,cost_summary(report,adena,seconds))
        return self._cost[1]

    def loot(self,report,seconds):
        from loot_values import loot_summary
        key=metric_key(report['value'],report['unpriced'],report['party_value'],
                       report['party_unpriced'],report.get('swept_qty',0),
                       report.get('party_swept_qty',0),seconds)
        if self._loot is None or self._loot[0]!=key:
            self._loot=(key,loot_summary(report,seconds))
        return self._loot[1]


class GrossRateFrame:
    """Lazy, refresh-local formatted XP/SP/Adena rates shared by both views.

    Do not cache across refreshes or share the widgets' commit state.
    A changed Decimal context or failed formatting must retry normally.
    """
    def __init__(self,seconds,xp,sp,adena):
        self.args=(seconds,xp,sp,adena)
        self.decimal=any(isinstance(v,Decimal) for v in self.args)
        self.snapshot=None

    def get(self):
        # Inputs belong to this one refresh. Only Decimal operands need a
        # policy check: history.rate uses ordinary arithmetic otherwise.
        key=metric_key() if self.decimal else None
        if self.snapshot is None or self.snapshot[0]!=key:
            seconds,*totals=self.args
            values=tuple(rate(n,seconds) for n in totals)
            self.snapshot=(key,values)
        return self.snapshot[1]


class PrestigeCards(ttk.Frame):
    def __init__(self,parent):
        super().__init__(parent);self.values=[];self.totals=[];self.labels=[];self.sigils=[];self.cards=[];self.columns=4;self.bind('<Configure>',self.reflow)
        for i,(name,icon,style) in enumerate((('XP gained','XP','Gold'),('SP gained','SP','Violet'),('Adena','◇','Gold'),('Items looted','□','Blue'))):
            self.columnconfigure(i,weight=1,uniform='prestige')
            card=ttk.Frame(self,style='Prestige.Card.TFrame',padding=(8,6))
            card.grid(row=0,column=i,sticky='nsew',padx=3,pady=3);self.cards.append(card)
            CardTrim(card).pack(fill='x',pady=(0,4))
            sigil=MetricSigil(card,('xp','sp','adena','loot')[i]);sigil.pack(anchor='w');self.sigils.append(sigil)
            label=tk.StringVar(master=self,value=name);value=tk.StringVar(master=self,value='0');detail=tk.StringVar(master=self,value='—')
            self.labels.append(label);self.values.append(value);self.totals.append(detail)
            title=ttk.Label(card,textvariable=label,style='CardLabel.TLabel');title.pack(anchor='w',pady=(1,0));sigil.title_widget=title
            ttk.Label(card,textvariable=value,style='Prestige.Value.TLabel').pack(anchor='w',pady=(1,2))
            ttk.Label(card,textvariable=detail,style='Prestige.Rate.TLabel').pack(anchor='w')
    def reflow(self,event):
        columns=1 if event.width<330 else 2 if event.width<660 else 4
        if columns==self.columns:return
        self.columns=columns
        for i in range(4):self.columnconfigure(i,weight=1 if i<columns else 0,uniform='prestige' if i<columns else '')
        for i,card in enumerate(self.cards):card.grid_configure(row=i//columns,column=i%columns)
    def theme_restyle(self,theme):
        for sigil in self.sigils:
            if theme=='classic':sigil.pack_forget()
            elif not sigil.winfo_manager():sigil.pack(anchor='w',before=sigil.title_widget)
    def update_metrics(self,seconds,adena,xp,kills,cost=None,unpriced=0,eta='—',kills_left='—',sp=0,loot=0,types=0,*,gross_rates=None):
        # Separate totals from rates: a moving clock does not change totals.
        # Only commit the snapshot after successful widget operations.
        totals_key=metric_key(xp,sp,adena,loot,types)
        if totals_key!=getattr(self,'_totals_key',None) or getattr(self,'_totals_pending',False):
            self._totals_pending=True
            for i,n in enumerate((xp,sp,adena,loot)):
                set_text(self.values[i],compact_number(n))
            set_text(self.totals[3],f'{types:,} item types')
            self._totals_key=totals_key
            self._totals_pending=False
        rates_key=metric_key(seconds,xp,sp,adena)
        if rates_key!=getattr(self,'_rates_key',None) or getattr(self,'_rates_pending',False):
            self._rates_pending=True
            rates=(gross_rates.get() if gross_rates is not None else tuple(rate(n,seconds) for n in (xp,sp,adena))) if seconds>0 else ('—',)*3
            for i,value in enumerate(rates):set_text(self.totals[i],value+' / h')
            self._rates_key=rates_key
            self._rates_pending=False

class SessionPanel(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,style='Prestige.Card.TFrame',padding=12)
        self.values={}
        CardTrim(self).pack(fill='x',pady=(0,5))
        ttk.Label(self,text='Current session',style='Prestige.Heading.TLabel').pack(anchor='w')
        ttk.Label(self,textvariable=app.session_clock,style='Prestige.Clock.TLabel').pack(anchor='center',pady=(6,6))
        ttk.Separator(self).pack(fill='x',pady=(0,9))
        self.show_details=tk.BooleanVar(master=self,value=False)
        self.detail_rows=ttk.Frame(self,style='Prestige.Inner.TFrame')
        for key,label in (('net','Net Adena / hour'),('kills','Kills / hour'),('xp','XP'),('sp','SP'),('adena','Adena'),('loot','Loot'),('xp_rate','XP / hour'),('sp_rate','SP / hour'),('adena_rate','Adena / hour')):
            row=ttk.Frame(self if key in ('net','kills') else self.detail_rows,style='Prestige.Inner.TFrame');row.pack(fill='x',pady=2)
            ttk.Label(row,text=label,style='CardLabel.TLabel').pack(side='left')
            var=tk.StringVar(master=self,value='—');self.values[key]=var
            ttk.Label(row,textvariable=var,style='Prestige.SessionValue.TLabel').pack(side='right')
        wrapped_label(self,text='* Net rate excludes costs that have no assigned price.',limit=320,
                      style='CardLabel.TLabel').pack(fill='x',pady=(5,0))
        self.details_toggle=ttk.Checkbutton(self,text='Show exact totals and rates',variable=self.show_details,command=self.toggle_details,style='Card.TCheckbutton')
        self.details_toggle.pack(anchor='w',pady=(7,0))
    def toggle_details(self):
        if self.show_details.get():self.detail_rows.pack(fill='x',pady=(5,0))
        else:self.detail_rows.pack_forget()
    def update_metrics(self,seconds,xp,sp,adena,loot,kills,cost=0,unpriced=0,*,gross_rates=None):
        totals_key=metric_key(xp,sp,adena,loot)
        if totals_key!=getattr(self,'_totals_key',None) or getattr(self,'_totals_pending',False):
            self._totals_pending=True
            for k,v in zip(('xp','sp','adena','loot'),(xp,sp,adena,loot)):
                set_text(self.values[k],f'{v:,}')
            self._totals_key=totals_key
            self._totals_pending=False
        rates_key=metric_key(seconds,xp,sp,adena,kills,cost,unpriced)
        if rates_key!=getattr(self,'_rates_key',None) or getattr(self,'_rates_pending',False):
            self._rates_pending=True
            xp_rate,sp_rate,adena_rate=gross_rates.get() if gross_rates is not None else tuple(rate(n,seconds) for n in (xp,sp,adena))
            data=dict(xp_rate=xp_rate,sp_rate=sp_rate,adena_rate=adena_rate,
                      net=rate(adena-cost,seconds)+('*' if unpriced else ''),kills=rate(kills,seconds))
            for k,v in data.items():set_text(self.values[k],v)
            self._rates_key=rates_key
            self._rates_pending=False

class RecentLoot(ttk.Frame):
    def __init__(self,parent,command):
        super().__init__(parent,style='Prestige.Card.TFrame',padding=12)
        CardTrim(self).pack(fill='x',pady=(0,5))
        ttk.Label(self,text='Recent loot',style='Prestige.Heading.TLabel').pack(anchor='w',pady=(0,3))
        wrapped_label(self,text='Latest acquisitions within the last 256 recorded events.',limit=320,
                      style='CardLabel.TLabel').pack(fill='x',pady=(0,5))
        self.rows=[];self.last=None
        for _ in range(4):
            line=ttk.Frame(self,style='Prestige.Inner.TFrame');line.pack(fill='x',pady=3)
            name=tk.StringVar(master=self);amount=tk.StringVar(master=self)
            ttk.Label(line,textvariable=amount,style='Prestige.SessionValue.TLabel').pack(side='right',padx=(6,0))
            label=ttk.Label(line,textvariable=name,style='CardBody.TLabel',wraplength=160);label.pack(side='left',fill='x',expand=True)
            label.bind('<Configure>',lambda e,w=label:w.configure(wraplength=max(55,e.width-4)))
            self.rows.append((name,amount))
        ttk.Button(self,text='Open loot & Adena →',command=command,style='Compact.TButton').pack(anchor='w',pady=(8,0))
        self.update_events([])
    def update_events(self,events):
        # Snapshot the bounded lookback so corrections also invalidate it.
        key=tuple(tuple(e) for e in events[-256:])
        if key==self.last and not getattr(self,'_redraw_pending',False):return
        RecentLoot.update_rows(self,tuple(recent_loot(key)))
        self.last=key

    def update_rows(self,rows):
        """Accept a precomputed bounded view from the live session cache."""
        rows=tuple(rows)
        # XP/SP and consumable events can change the source snapshot without
        # changing any visible loot row. Skip even Tcl reads in that case.
        if rows!=getattr(self,'last_rows',None) or getattr(self,'_redraw_pending',False):
            self._redraw_pending=True
            for i,(name,amount) in enumerate(self.rows):
                item,q=rows[i] if i<len(rows) else ('No recent loot' if i==0 else '',None)
                set_text(name,item);set_text(amount,f'× {q:,}' if q is not None else '')
            self.last_rows=rows
            self._redraw_pending=False
        # Invalidate the standalone event key after a successful external
        # rows update. update_events commits its own key after this returns.
        self.last=None

class PrestigeTrend(RateTrend):
    """Four approved session-average series, plus the existing kills series."""
    LABELS=('XP','SP','Adena','Loot','Kills')
    def __init__(self,parent,appearance):
        # Use the same native canvas drawing and bounded active-time sampling.
        super().__init__(parent,appearance,extended=True)

class SidebarOrnament(tk.Canvas):
    def __init__(self,parent,appearance):
        super().__init__(parent,width=1,height=30,highlightthickness=0,borderwidth=0)
        self.appearance=appearance;self.bind('<Configure>',lambda _:self.redraw())
    def redraw(self):
        p=self.appearance.palette;self.configure(background=p['field']);self.delete('all')
        w=self.winfo_width();x=w/2;y=21
        if self.appearance.theme=='classic':
            self.create_line(12,y,w-12,y,fill=p['border']);return
        self.create_line(12,y,x-11,y,fill=p['gold']);self.create_line(x+11,y,w-12,y,fill=p['gold'])
        self.create_polygon(x,y-9,x+7,y,x,y+9,x-7,y,outline=p['gold'],fill='')
        self.create_polygon(x,y-4,x+3,y,x,y+4,x-3,y,fill=p['gold'],outline='')
