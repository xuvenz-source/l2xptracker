"""Inventory-style quantities; artwork is optional and explicitly mapped.

No external lookups, guessed item IDs, or extracted game assets. User-owned
PNG icons can be supplied through a local manifest. Missing/invalid artwork
always has a neutral fallback with the full item name and exact quantity.
"""
import json
from pathlib import Path
from collections import OrderedDict
import tkinter as tk
from tkinter import ttk

ICON_SIZE=32
CACHE_LIMIT=128

def loot_tiles(loot):
    return tuple((name,qty) for name,qty in sorted(loot.items(),key=lambda x:(x[0].casefold(),x[0]))
                 if isinstance(name,str) and name.strip() and type(qty) is int and qty>0)

def icon_key(name):
    return ' '.join(name.split()).casefold()

class ItemIcons:
    def __init__(self,root):
        self.root=Path(root).resolve()
        self.mapping={};self.cache=OrderedDict()
        try:
            path=self.root/'manifest.json'
            if path.stat().st_size>256*1024:return
            raw=json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(raw,dict):return
            for name,file in raw.items():
                if not isinstance(name,str) or not name.strip() or not isinstance(file,str):continue
                # Only simple local filenames; no nested paths or traversal.
                if Path(file).name!=file or '/' in file or '\\' in file or not file.lower().endswith('.png'):continue
                key=icon_key(name)
                if key in self.mapping:self.mapping[key]=None
                else:self.mapping[key]=file
        except (OSError,ValueError,TypeError):pass

    def image(self,name):
        from PIL import Image
        file=self.mapping.get(icon_key(name))
        if not file:return None
        try:
            path=(self.root/file).resolve()
            if path.parent!=self.root or path.stat().st_size>1024*1024:return None
            stat=path.stat()
            key=(path,stat.st_mtime_ns,stat.st_size)
            if key in self.cache:
                self.cache.move_to_end(key);return self.cache[key].copy()
            with Image.open(path) as src:
                if src.format!='PNG' or not 1<=src.width<=256 or not 1<=src.height<=256:return None
                icon=src.convert('RGBA').resize((ICON_SIZE,ICON_SIZE),Image.Resampling.NEAREST)
            self.cache[key]=icon
            if len(self.cache)>CACHE_LIMIT:self.cache.popitem(last=False)
            return icon.copy()
        except (OSError,ValueError,Image.DecompressionBombError):return None


class LootTileGrid(ttk.Frame):
    """Inventory-like artwork and count overlay; names remain visible."""
    def __init__(self,parent,icons=None,columns=3):
        super().__init__(parent)
        self.icons=icons;self.columns=max(1,int(columns));self.tiles=();self.photos=[]
        self.drawn=False

    def update_loot(self,loot):
        from PIL import ImageTk
        tiles=loot_tiles(loot)
        if self.drawn and self.tiles==tiles:return
        self.drawn=False
        for child in self.winfo_children():child.destroy()
        self.photos=[]
        for i in range(self.columns):self.columnconfigure(i,weight=1,uniform='loot')
        if not tiles:ttk.Label(self,text='No attributed item drops.').grid(row=0,column=0,columnspan=self.columns,sticky='w',pady=5)
        for i,(name,qty) in enumerate(tiles):
            tile=ttk.Frame(self,padding=3)
            tile.grid(row=i//self.columns,column=i%self.columns,sticky='nsew')
            icon=tk.Canvas(tile,width=42,height=42,bg='#252932',highlightbackground='#6b6251',highlightthickness=1)
            icon.pack(anchor='w')
            image=self.icons.image(name) if self.icons else None
            if image is not None:
                photo=ImageTk.PhotoImage(image,master=icon)
                self.photos.append(photo);icon.create_image(21,21,image=photo)
            else:icon.create_text(21,16,text='◇',fill='#a9aeb6',font=('Segoe UI',18))
            # Preserve the complete quantity in the label even if its
            # overlay would exceed the square icon width.
            count=f'{qty:,}'
            overlay=count if len(count)<=6 else '×…'
            icon.create_rectangle(0,29,42,42,fill='#181a20',outline='')
            icon.create_text(40,40,text=overlay,anchor='se',fill='#ffffff',font=('Segoe UI',8))
            ttk.Label(tile,text=name,wraplength=130).pack(anchor='w')
            ttk.Label(tile,text='× '+count).pack(anchor='w')
        self.tiles=tiles;self.drawn=True
