"""Lightweight native vector accents; no image assets or extra dependencies."""
import tkinter as tk

def mix(a,b,t):
    return '#%02x%02x%02x'%tuple(round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t) for i in (1,3,5))

def gradient_bands(points,bottom,steps=12):
    """Nested polygons from baseline to line; input points are flat x/y."""
    if len(points)<4:return []
    return [(points[0],bottom,*[v for x,y in zip(points[::2],points[1::2]) for v in (x,bottom+(y-bottom)*i/steps)],points[-2],bottom) for i in range(steps,0,-1)]

class MetricSigil(tk.Canvas):
    def __init__(self,parent,kind):
        super().__init__(parent,width=38,height=38,highlightthickness=0,borderwidth=0,takefocus=0)
        self.kind=kind;self.theme='prestige';self.palette=None
    def draw(self,palette):
        self.palette=palette;self.configure(background=palette['panel']);self.delete('all')
        c=palette['gold'] if self.kind in ('xp','adena') else palette['blue']
        self.create_polygon(19,1,37,19,19,37,1,19,fill=mix(palette['panel'],c,.08),outline=mix(palette['panel'],c,.65))
        self.create_polygon(19,5,33,19,19,33,5,19,fill='',outline=mix(palette['panel'],c,.35))
        if self.kind=='xp':
            self.create_polygon(19,8,24,17,20,17,20,28,16,28,16,17,12,17,fill=c,outline='')
        elif self.kind=='sp':
            self.create_polygon(19,8,22,16,30,19,22,22,19,30,16,22,8,19,16,16,fill=c,outline='')
        elif self.kind=='adena':
            for y in (23,19,15):self.create_oval(10,y-5,28,y+4,fill=mix(palette['panel'],c,.35),outline=c)
            self.create_line(13,12,25,12,fill=c)
        else:
            self.create_rectangle(10,15,28,26,fill=mix(palette['panel'],c,.2),outline=c)
            self.create_arc(10,8,28,22,start=0,extent=180,style='arc',outline=c,width=2)
            self.create_line(10,19,28,19,fill=c);self.create_rectangle(17,17,21,22,fill=c,outline='')


class CardTrim(tk.Canvas):
    """Decorative horizontal metallic edge; classic collapses it to a single line."""
    def __init__(self,parent):
        super().__init__(parent,height=8,width=1,highlightthickness=0,borderwidth=0,takefocus=0)
        self.palette=None;self.theme='classic';self.bind('<Configure>',lambda e:self.redraw())
    def draw(self,palette,theme):
        self.palette=palette;self.theme=theme;self.configure(height=8 if theme=='prestige' else 1);self.redraw()
    def redraw(self):
        if self.palette is None:return
        p=self.palette;self.configure(background=p['panel']);self.delete('all')
        w=self.winfo_width()
        if w<8:return
        if self.theme=='classic':
            self.create_line(0,0,w,0,fill=p['border']);return
        for y,t in ((1,.24),(2,.75),(3,.44),(4,.18)):
            self.create_line(6,y,w-6,y,fill=mix(p['panel'],p['gold'],t))
        for x in (4,w-5):
            self.create_polygon(x,0,x+4,4,x,8,x-4,4,fill=p['gold'],outline='')
