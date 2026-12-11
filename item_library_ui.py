"""Local item artwork management, independent of recorded farming history."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from inventory_tiles import ItemIcons
from settings import settings_path
from workspace_widgets import PageHeader,wrapped_label
from diagnostics import diagnostic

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
        PageHeader(self,'Item artwork','Install the optional Chronicle 1 icon library once for all inventory views. Artwork is local; gameplay does not download images.').pack(fill='x',pady=(0,10))
        panel=ttk.LabelFrame(self,text='Installed catalogue',padding=12)
        panel.pack(fill='x',pady=(0,8))
        self.summary=tk.StringVar(master=self)
        wrapped_label(panel,textvariable=self.summary,limit=540,style='TLabel').pack(fill='x')
        self.status=tk.StringVar(master=self)
        wrapped_label(panel,textvariable=self.status,limit=540).pack(fill='x',pady=(4,8))
        actions=ttk.Frame(panel);actions.pack(anchor='w')
        self.install_button=ttk.Button(actions,text='Install icon pack…',style='Primary.TButton',command=self.install)
        self.install_button.pack(side='left')
        self.refresh_button=ttk.Button(actions,text='Refresh',command=self.refresh)
        self.refresh_button.pack(side='left',padx=6)
        ttk.Button(panel,text='Get icon library',command=self.download).pack(anchor='w',pady=(10,0))
        wrapped_label(panel,text='Keep the ZIP and its .sha256 file together. Select the ZIP; the installer verifies it before activation. Existing manual artwork assignments are preserved.',limit=540).pack(fill='x',pady=(6,0))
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

    @property
    def installing(self):return self.result is not None

    def set_install_controls(self,busy):
        state='disabled' if busy else 'normal'
        self.install_button.configure(state=state);self.refresh_button.configure(state=state)

    def install(self):
        if self.installing:return
        path=filedialog.askopenfilename(parent=self,title='Choose ZIP with adjacent .sha256 file',filetypes=[('Icon pack ZIP','*.zip')])
        if not path or not self.winfo_exists() or self.installing:return
        from icon_pack import install_icon_pack
        result=queue.Queue(maxsize=1);root=self.icons.root
        self.result=result;self.set_install_controls(True)
        self.status.set('Verifying and installing artwork…')
        def work():
            try:result.put((True,install_icon_pack(path,root)))
            except Exception as exc:result.put((False,str(exc)))
        try:
            # Establish the completion route before any filesystem writes.
            self.poll_job=self.after(100,self.poll)
            threading.Thread(target=work,name='icon-library-install',daemon=True).start()
        except Exception as exc:
            if self.poll_job is not None:
                try:self.after_cancel(self.poll_job)
                except tk.TclError:pass
                self.poll_job=None
            self.result=None;self.set_install_controls(False)
            self.status.set('Artwork installation could not start.')
            messagebox.showerror('Item artwork',str(exc),parent=self);return

    def poll(self):
        self.poll_job=None
        if self.result is None:return
        try:ok,result=self.result.get_nowait()
        except queue.Empty:
            try:self.poll_job=self.after(100,self.poll)
            except Exception:diagnostic('Artwork completion poll scheduling failed; heartbeat will retry',exc_info=True)
            return
        self.result=None;self.set_install_controls(False)
        if not ok:
            self.status.set('Artwork installation failed; previous catalogue retained.')
            messagebox.showerror('Item artwork',result,parent=self);return
        try:
            self.refresh()
            self.on_installed()
        except Exception:
            diagnostic('Installed artwork refresh failed',exc_info=True)
            self.status.set('Artwork installed, but some views could not refresh. Refresh or reopen the application.')
            return
        self.status.set(f"Installed {result['mapped_names']:,} mappings and {result['unique_images']:,} unique icons.")

    def cleanup(self,event):
        if event.widget is not self:return
        if self.poll_job is not None:
            try:self.after_cancel(self.poll_job)
            except tk.TclError:pass
            self.poll_job=None
        self.icons.cache.clear()
