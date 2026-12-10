"""Local item artwork management, independent of recorded farming history."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from inventory_tiles import ItemIcons
from settings import settings_path

PACK_URL='https://github.com/xuvenz-source/l2xptracker/releases/tag/item-icons-c1-48580006339'


def artwork_counts(icons):
    return (sum(bool(v) for v in icons.catalogue_mapping.values()),
            sum(bool(v) for v in icons.mapping.values()))


class ItemLibraryPage(ttk.Frame):
    def __init__(self,parent,on_installed):
        super().__init__(parent)
        self.on_installed=on_installed
        self.icons=ItemIcons(settings_path().with_name('item-icons'))
        self.result=None;self.poll_job=None
        ttk.Label(self,text='Item artwork',style='Title.TLabel').pack(anchor='w',pady=(0,5))
        ttk.Label(self,text='Install the optional Chronicle 1 icon library once for all inventory views. Artwork is local; gameplay does not download images.',style='Muted.TLabel',wraplength=540).pack(anchor='w',pady=(0,10))
        panel=ttk.LabelFrame(self,text='Installed catalogue',padding=12)
        panel.pack(fill='x',pady=(0,8))
        self.summary=tk.StringVar(master=self)
        ttk.Label(panel,textvariable=self.summary,wraplength=540).pack(anchor='w')
        self.status=tk.StringVar(master=self)
        ttk.Label(panel,textvariable=self.status,style='Muted.TLabel',wraplength=540).pack(anchor='w',pady=(4,8))
        actions=ttk.Frame(panel);actions.pack(anchor='w')
        self.install_button=ttk.Button(actions,text='Install icon pack…',style='Primary.TButton',command=self.install)
        self.install_button.pack(side='left')
        ttk.Button(actions,text='Refresh',command=self.refresh).pack(side='left',padx=6)
        ttk.Button(panel,text='Get icon library',command=self.download).pack(anchor='w',pady=(10,0))
        ttk.Label(panel,text='Keep the ZIP and its .sha256 file together. Select the ZIP; the installer verifies it before activation. Existing manual artwork assignments are preserved.',style='Muted.TLabel',wraplength=540).pack(anchor='w',pady=(6,0))
        self.bind('<Destroy>',self.cleanup,add='+')
        self.refresh()

    def download(self):
        import webbrowser
        webbrowser.open(PACK_URL)

    def refresh(self):
        if self.result is not None:return
        self.icons.reload()
        catalogue,manual=artwork_counts(self.icons)
        self.summary.set(f'{catalogue:,} catalogue mappings · {manual:,} manual assignments')
        self.status.set('Catalogue installed.' if catalogue else 'No active item catalogue. Missing artwork uses a placeholder.')

    def install(self):
        if self.result is not None:return
        path=filedialog.askopenfilename(parent=self,title='Choose ZIP with adjacent .sha256 file',filetypes=[('Icon pack ZIP','*.zip')])
        if not path or not self.winfo_exists():return
        from icon_pack import install_icon_pack
        result=queue.Queue(maxsize=1);root=self.icons.root
        self.result=result;self.install_button.configure(state='disabled')
        self.status.set('Verifying and installing artwork…')
        def work():
            try:result.put((True,install_icon_pack(path,root)))
            except Exception as exc:result.put((False,str(exc)))
        try:
            threading.Thread(target=work,name='icon-library-install',daemon=True).start()
        except Exception as exc:
            self.result=None;self.install_button.configure(state='normal')
            self.refresh();messagebox.showerror('Item artwork',str(exc),parent=self);return
        self.poll_job=self.after(100,self.poll)

    def poll(self):
        self.poll_job=None
        if self.result is None:return
        try:ok,result=self.result.get_nowait()
        except queue.Empty:
            self.poll_job=self.after(100,self.poll);return
        self.result=None;self.install_button.configure(state='normal');self.refresh()
        if not ok:
            messagebox.showerror('Item artwork',result,parent=self);return
        self.status.set(f"Installed {result['mapped_names']:,} mappings and {result['unique_images']:,} unique icons.")
        self.on_installed()

    def cleanup(self,event):
        if event.widget is not self:return
        if self.poll_job is not None:
            try:self.after_cancel(self.poll_job)
            except tk.TclError:pass
            self.poll_job=None
        self.icons.cache.clear()
