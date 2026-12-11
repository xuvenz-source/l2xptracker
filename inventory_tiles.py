"""Inventory-style quantities; artwork is optional and explicitly mapped.

No external lookups, guessed item IDs, or extracted game assets. User-owned
PNG icons can be supplied through a local manifest. Missing/invalid artwork
always has a neutral fallback with the full item name and exact quantity.
"""
import json,hashlib,io,os,tempfile
from pathlib import Path
from collections import OrderedDict
import tkinter as tk
from tkinter import ttk

ICON_SIZE=32
CACHE_LIMIT=128
PAGE_SIZE=48
MANIFEST_LIMIT=256*1024
CATALOGUE_MANIFEST_LIMIT=2*1024*1024
CATALOGUE_CHRONICLES=('lu4','c1','c2','c3','c4','c5','il','ct1','gf')
ICON_FILE_LIMIT=1024*1024

def inventory_columns(width,compact,limit):
    """Fit the fixed-size artwork or wrapped detail label within the viewport."""
    return max(1,min(limit,max(0,int(width))//(44 if compact else 144)))


def loot_tiles(loot):
    valid=((name,qty) for name,qty in loot.items()
           if isinstance(name,str) and name.strip() and type(qty) is int and qty>0)
    return tuple(sorted(valid,key=lambda x:(x[0].casefold(),x[0])))

def _ordered_tiles(loot,needle,order):
    if order not in ('name','quantity'):raise ValueError('Unknown item sort')
    rows=[(name,qty) for name,qty in loot.items()
          if isinstance(name,str) and name.strip() and type(qty) is int and qty>0
          and (not needle or needle in name.casefold())]
    key=(lambda r:(-r[1],r[0].casefold(),r[0])) if order=='quantity' else (lambda r:(r[0].casefold(),r[0]))
    rows.sort(key=key)
    return tuple(rows)


def _page_slice(rows,page,page_size):
    if type(page_size) is not int or not 1<=page_size<=PAGE_SIZE:raise ValueError('Invalid page size')
    pages=max(1,(len(rows)+page_size-1)//page_size)
    page=max(0,min(pages-1,int(page)))
    return dict(tiles=rows[page*page_size:(page+1)*page_size],page=page,
                pages=pages,matching=len(rows))


def tile_page(loot,query='',order='name',page=0,*,page_size=PAGE_SIZE):
    """Bounded display slice, exact quantities, deterministic sorting."""
    return _page_slice(_ordered_tiles(loot,query.strip().casefold(),order),page,page_size)


class LootPageCache:
    """One bounded ordered projection; page navigation need not sort again.

    Compare exact item/quantity values rather than mapping identity, so an
    in-place correction cannot reuse old quantities. Large inputs bypass
    the cache; no limit on displayed or recorded loot.
    """
    LIMIT=1024

    def __init__(self):
        self.invalidate()

    def invalidate(self):
        self.key=None
        self.rows=()

    def get(self,loot,query='',order='name',page=0,*,page_size=PAGE_SIZE):
        needle=query.strip().casefold()
        if len(loot)>self.LIMIT:
            self.invalidate()
            return tile_page(loot,query,order,page,page_size=page_size)
        # The window uses exact string/int counters. Unusual mutable or
        # noncanonical values go through the existing validation path.
        if not all(type(n) is str and type(q) is int for n,q in loot.items()):
            self.invalidate()
            return tile_page(loot,query,order,page,page_size=page_size)
        key=(needle,order,tuple(loot.items()))
        if key!=self.key:
            rows=_ordered_tiles(loot,needle,order)
            self.key=key;self.rows=rows
        return _page_slice(self.rows,page,page_size)


def item_yield_text(qty,kills):
    if type(kills) is not int or kills<=0:return None
    from fractions import Fraction
    cents=round(Fraction(qty*100,kills))
    return f'{cents//100:,}.{cents%100:02d} / est. kill'


def quantity_badge(qty):
    """Inventory convention: 1–99 exact; 100 and above display 99+."""
    if type(qty) is not int or qty<=0:raise ValueError('Invalid item quantity')
    return str(qty) if qty<100 else '99+'


def loot_tooltip_text(name,qty,kills=None):
    rate=item_yield_text(qty,kills)
    return f'{name} ({qty:,})'+(f'\n{rate}' if rate is not None else '')


class LootTooltip:
    """One popup per inventory grid; no pending callbacks or retained images."""
    def __init__(self,parent):
        self.parent=parent
        self.popup=None
        self.owner=None

    def hide(self,owner=None):
        if owner is not None and owner is not self.owner:return
        popup=self.popup;self.popup=None;self.owner=None
        if popup is not None:
            try:popup.destroy()
            except tk.TclError:pass

    def show(self,widget,text):
        self.hide()
        try:
            popup=tk.Toplevel(self.parent)
            self.popup=popup;self.owner=widget
            popup.withdraw();popup.overrideredirect(True)
            tk.Label(popup,text=text,justify='left',anchor='w',wraplength=320,
                     bg='#24221d',fg='#f4e7cb',relief='solid',bd=1,
                     font=('Segoe UI',10),padx=8,pady=5).pack()
            popup.update_idletasks()
            # Place below/right of the tile, flipping above when necessary.
            # Virtual root may include monitors with negative coordinates.
            left=widget.winfo_vrootx();top=widget.winfo_vrooty()
            right=left+widget.winfo_vrootwidth();bottom=top+widget.winfo_vrootheight()
            width=popup.winfo_reqwidth();height=popup.winfo_reqheight()
            x=min(max(left,widget.winfo_rootx()+4),max(left,right-width))
            y=widget.winfo_rooty()+widget.winfo_height()+4
            if y+height>bottom:y=widget.winfo_rooty()-height-4
            y=min(max(top,y),max(top,bottom-height))
            popup.geometry(f'{x:+d}{y:+d}')
            popup.deiconify();popup.lift()
        except tk.TclError:self.hide()

    def bind(self,widget,text):
        for event in ('<Enter>','<FocusIn>'):
            widget.bind(event,lambda e:self.show(widget,text),add='+')
        for event in ('<Leave>','<FocusOut>','<Escape>','<Destroy>','<ButtonPress>'):
            widget.bind(event,lambda e:self.hide(widget),add='+')


def icon_key(name):
    return ' '.join(name.split()).casefold()

class _ManifestPairs(list):
    """Preserve duplicate JSON object keys so ambiguity is not lost."""


def _safe_filename(file):
    return (isinstance(file,str) and bool(file) and Path(file).name==file
            and not any(c in file for c in '/\\\\:') and file.lower().endswith('.png'))


def _read_bounded(path,limit):
    with Path(path).open('rb') as source:data=source.read(limit+1)
    if not 0<len(data)<=limit:raise ValueError('Unsupported artwork or manifest size')
    return data


def _atomic_bytes(path,data):
    fd,name=tempfile.mkstemp(prefix='.item-icon-',suffix='.tmp',dir=path.parent)
    temp=Path(name)
    try:
        with os.fdopen(fd,'wb') as target:
            target.write(data);target.flush();os.fsync(target.fileno())
        os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)


def _editable_manifest(root):
    path=root/'manifest.json'
    if path.is_symlink():raise ValueError('Icon manifest must be a local regular file')
    if not path.exists():return {}
    if not path.is_file():raise ValueError('Invalid icon manifest')
    raw=json.loads(_read_bounded(path,MANIFEST_LIMIT).decode('utf-8'),object_pairs_hook=_ManifestPairs)
    if not isinstance(raw,_ManifestPairs):raise ValueError('Invalid icon manifest')
    result={};seen=set()
    for name,file in raw:
        if (not isinstance(name,str) or not name.strip() or len(name)>256
                or icon_key(name) in seen or not _safe_filename(file)):
            raise ValueError('Resolve invalid or ambiguous icon mappings before editing')
        seen.add(icon_key(name));result[name]=file
    return result


def import_item_icon(root,name,source):
    """Import user-provided PNG pixels, not game files or inferred item IDs.

    Single UI writer; existing ambiguous manifests are never rewritten.
    A content-addressed image is committed before the atomic manifest.
    A failed manifest write may leave an unused image, but no broken mapping.
    """
    from PIL import Image
    if not isinstance(name,str) or not name.strip() or len(name)>256:raise ValueError('Invalid item name')
    raw=_read_bounded(source,ICON_FILE_LIMIT)
    with Image.open(io.BytesIO(raw),formats=['PNG']) as image:
        if image.format!='PNG' or not 1<=image.width<=256 or not 1<=image.height<=256:
            raise ValueError('Choose a PNG no larger than 256 × 256 pixels')
        if getattr(image,'n_frames',1)!=1:raise ValueError('Animated artwork is unsupported')
        rgba=image.convert('RGBA')
        # New image discards metadata, EXIF and embedded profiles.
        clean=Image.frombytes('RGBA',rgba.size,rgba.tobytes())
        output=io.BytesIO();clean.save(output,format='PNG')
    data=output.getvalue()
    if len(data)>ICON_FILE_LIMIT:raise ValueError('Encoded artwork exceeds size limit')
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    mapping=_editable_manifest(root)
    name_key=icon_key(name)
    previous=next((k for k in mapping if icon_key(k)==name_key),None)
    if previous is not None:del mapping[previous]
    file='icon-'+hashlib.sha256(data).hexdigest()+'.png'
    mapping[name]=file
    manifest=(json.dumps(mapping,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode('utf-8')
    if len(manifest)>MANIFEST_LIMIT:raise ValueError('Icon manifest exceeds size limit')
    destination=root/file
    if destination.is_symlink():raise ValueError('Unsafe icon destination')
    if destination.exists():
        if not destination.is_file() or _read_bounded(destination,ICON_FILE_LIMIT)!=data:
            raise ValueError('Existing icon content does not match its identity')
    else:_atomic_bytes(destination,data)
    _atomic_bytes(root/'manifest.json',manifest)
    return destination


def remove_item_icon(root,name):
    """Remove only the explicit mapping; shared PNG files are never deleted."""
    if not isinstance(name,str) or not name.strip() or len(name)>256:raise ValueError('Invalid item name')
    root=Path(root).resolve();mapping=_editable_manifest(root)
    key=icon_key(name)
    previous=next((k for k in mapping if icon_key(k)==key),None)
    if previous is None:return False
    del mapping[previous]
    manifest=(json.dumps(mapping,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode('utf-8')
    if len(manifest)>MANIFEST_LIMIT:raise ValueError('Icon manifest exceeds size limit')
    _atomic_bytes(root/'manifest.json',manifest)
    return True


class ItemIcons:
    def __init__(self,root):
        self.root=Path(root).resolve()
        self.mapping={};self.catalogue_mapping={};self.catalogue_root=None;self.cache=OrderedDict()
        self.reload()

    def reload(self):
        """Explicit user refresh; discard stale mapping and cached pixels."""
        self.mapping.clear();self.cache.clear()
        self.catalogue_mapping={};self.catalogue_root=None
        self.load_catalogue()
        try:
            path=self.root/'manifest.json'
            if path.is_symlink() or not path.is_file():return
            raw=json.loads(_read_bounded(path,MANIFEST_LIMIT).decode('utf-8'),object_pairs_hook=_ManifestPairs)
            if not isinstance(raw,_ManifestPairs):return
            for name,file in raw:
                if not isinstance(name,str) or not name.strip():continue
                key=icon_key(name)
                # Even an invalid duplicate is ambiguous: do not let a
                # later entry replace an earlier mapping silently.
                if key in self.mapping:
                    self.mapping[key]=None
                    continue
                # Only simple local filenames; no nested paths or traversal.
                if not _safe_filename(file):
                    self.mapping[key]=None
                    continue
                self.mapping[key]=file
        except (OSError,ValueError,TypeError):pass

    def load_catalogue(self):
        """Read the explicitly activated local catalogue, separate from overrides."""
        try:
            active=self.root/'active-catalogue.json'
            if active.is_symlink() or not active.is_file():return
            value=json.loads(_read_bounded(active,4096).decode('utf-8'))
            if not isinstance(value,dict) or value.get('chronicle') not in CATALOGUE_CHRONICLES:return
            pack=value.get('pack')
            if pack is not None:
                import re
                if not isinstance(pack,str) or not re.fullmatch(r'pack-[a-z0-9_]{8,32}',pack):return
            directory=(self.root/'catalogue'/(pack or value['chronicle'])).resolve()
            if directory.parent!=(self.root/'catalogue') or not directory.is_dir():return
            manifest=directory/'manifest.json'
            if manifest.is_symlink() or not manifest.is_file():return
            raw=json.loads(_read_bounded(manifest,CATALOGUE_MANIFEST_LIMIT).decode('utf-8'),object_pairs_hook=_ManifestPairs)
            if not isinstance(raw,_ManifestPairs):return
            result={}
            for name,file in raw:
                if not isinstance(name,str) or not name.strip() or len(name)>256:continue
                k=icon_key(name)
                result[k]=file if k not in result and _safe_filename(file) else None
            self.catalogue_mapping=result;self.catalogue_root=directory
        except (OSError,ValueError,TypeError):pass

    def image(self,name):
        from PIL import Image
        if not isinstance(name,str):return None
        k=icon_key(name)
        if k in self.mapping:
            root=self.root;file=self.mapping[k]
        else:
            root=self.catalogue_root;file=self.catalogue_mapping.get(k)
        if not file or root is None:return None
        try:
            path=(root/file).resolve()
            if path.parent!=root or not path.is_file():return None
            stat=path.stat()
            if not 0<stat.st_size<=ICON_FILE_LIMIT:return None
            key=(path,stat.st_mtime_ns,stat.st_size)
            if key in self.cache:
                self.cache.move_to_end(key);return self.cache[key].copy()
            with Image.open(io.BytesIO(_read_bounded(path,ICON_FILE_LIMIT)),formats=['PNG']) as src:
                if src.format!='PNG' or not 1<=src.width<=256 or not 1<=src.height<=256 or getattr(src,'n_frames',1)!=1:return None
                rgba=src.convert('RGBA')
                scale=ICON_SIZE/max(rgba.size)
                size=tuple(max(1,round(n*scale)) for n in rgba.size)
                resized=rgba.resize(size,Image.Resampling.NEAREST)
                icon=Image.new('RGBA',(ICON_SIZE,ICON_SIZE))
                icon.paste(resized,((ICON_SIZE-size[0])//2,(ICON_SIZE-size[1])//2))
            self.cache[key]=icon
            if len(self.cache)>CACHE_LIMIT:self.cache.popitem(last=False)
            return icon.copy()
        except (OSError,ValueError,Image.DecompressionBombError):return None


class LootTileGrid(ttk.Frame):
    """Inventory-like artwork and count overlay; names remain visible."""
    def __init__(self,parent,icons=None,columns=3,on_icon_import=None,on_icon_remove=None,compact=False):
        super().__init__(parent)
        self.icons=icons;self.columns=max(1,int(columns));self.tiles=();self.photos=[]
        self.drawn=False;self.on_icon_import=on_icon_import;self.on_icon_remove=on_icon_remove
        self.compact=bool(compact);self.tooltip=LootTooltip(self)
        self.bind('<Destroy>',lambda e:self.tooltip.hide() if e.widget is self else None,add='+')

    def artwork_menu(self,event,name):
        # Keep one menu per tile. Tk posts asynchronously; destroying the
        # menu immediately after tk_popup would prevent user selection.
        menu=getattr(event.widget,'_loot_artwork_menu',None)
        if menu is None:
            menu=tk.Menu(event.widget,tearoff=False)
            event.widget._loot_artwork_menu=menu
            menu.add_command(label='Assign or replace artwork…',command=lambda:self.on_icon_import(name))
            menu.add_command(label='Remove artwork assignment',command=lambda:self.on_icon_remove(name))
        mapped=self.icons is not None and bool(self.icons.mapping.get(icon_key(name)))
        menu.entryconfigure(1,state='normal' if mapped else 'disabled')
        x,y=event.x_root,event.y_root
        if getattr(event,'keysym','') in ('Menu','F10'):
            x=event.widget.winfo_rootx();y=event.widget.winfo_rooty()+event.widget.winfo_height()
        try:menu.tk_popup(x,y)
        finally:menu.grab_release()
        return 'break'

    def reload_icons(self):
        if self.icons is not None:self.icons.reload()
        self.drawn=False

    def set_compact(self,compact,columns):
        compact=bool(compact);columns=max(1,int(columns))
        if (compact,columns)==(self.compact,self.columns):return
        self.tooltip.hide()
        for i in range(self.columns):self.columnconfigure(i,weight=0,uniform='')
        self.compact=compact;self.columns=columns;self.drawn=False

    def reflow(self,width,limit):
        if width<=1:return False
        columns=inventory_columns(width,self.compact,limit)
        if columns==self.columns:return False
        self.tooltip.hide()
        for i in range(self.columns):self.columnconfigure(i,weight=0,uniform='')
        self.columns=columns
        if not self.drawn:return True
        for i in range(columns):self.columnconfigure(i,weight=0 if self.compact else 1,uniform='loot')
        children=self.winfo_children()
        if not self.tiles:
            if children:children[0].grid_configure(columnspan=columns)
        else:
            for i,child in enumerate(children):
                child.grid_configure(row=i//columns,column=i%columns)
        return True

    def update_loot(self,loot,*,kills=None,order='name'):
        self.update_page(tile_page(loot,order=order)['tiles'],kills=kills)

    def update_page(self,tiles,*,kills=None):
        """Draw an already validated, ordered and bounded display page."""
        from PIL import ImageTk
        if not isinstance(tiles,tuple) or len(tiles)>PAGE_SIZE:raise ValueError('Invalid loot page')
        if self.drawn and self.tiles==tiles and self.kills==kills:return False
        self.drawn=False
        self.tooltip.hide()
        for child in self.winfo_children():child.destroy()
        self.photos=[]
        for i in range(self.columns):self.columnconfigure(i,weight=0 if self.compact else 1,uniform='loot')
        if not tiles:ttk.Label(self,text='No recorded items match.').grid(row=0,column=0,columnspan=self.columns,sticky='w',pady=5)
        for i,(name,qty) in enumerate(tiles):
            tile=ttk.Frame(self,padding=2 if self.compact else 3)
            tile.grid(row=i//self.columns,column=i%self.columns,sticky='nsew')
            icon=tk.Canvas(tile,width=36,height=36,bg='#252932',highlightbackground='#6b6251',highlightthickness=1,takefocus=True)
            icon.pack(anchor='w')
            if self.on_icon_import is not None:
                if self.on_icon_remove is not None:
                    icon.configure(takefocus=True)
                    for sequence in ('<Button-3>','<Shift-F10>','<Menu>'):
                        icon.bind(sequence,lambda event,item=name:self.artwork_menu(event,item))
                else:icon.bind('<Button-3>',lambda event,item=name:self.on_icon_import(item))
            image=self.icons.image(name) if self.icons else None
            if image is not None:
                photo=ImageTk.PhotoImage(image,master=icon)
                self.photos.append(photo);icon.create_image(18,18,image=photo)
            else:icon.create_text(18,15,text='◇',fill='#a9aeb6',font=('Segoe UI',18))
            count=f'{qty:,}'
            overlay=quantity_badge(qty)
            # Small shadowed badge leaves most of the original icon visible.
            icon.create_text(3,35,text=overlay,anchor='sw',fill='#111111',font=('Segoe UI',8,'bold'))
            icon.create_text(2,34,text=overlay,anchor='sw',fill='#ffffff',font=('Segoe UI',8,'bold'))
            self.tooltip.bind(icon,loot_tooltip_text(name,qty,kills))
            if not self.compact:
                ttk.Label(tile,text=name,wraplength=130).pack(anchor='w')
                ttk.Label(tile,text='× '+count).pack(anchor='w')
                rate=item_yield_text(qty,kills)
                if rate is not None:ttk.Label(tile,text=rate,style='Muted.TLabel').pack(anchor='w')
        self.tiles=tiles;self.kills=kills;self.drawn=True
        return True
