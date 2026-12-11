"""Integrated release updater; only the file replacement helper is separate."""
import queue, sys, threading, shutil
from pathlib import Path
from urllib.error import HTTPError
from tkinter import ttk, messagebox
import tkinter as tk
from updater import check_release, stage_update, launch_helper, update_failure_detail
from preferences import failed_update,load_update_channel
from version import BUILD_CHANNEL
from updater_view import UpdateView,download_offer
from diagnostics import diagnostic

CHECK_INTERVAL_MS=30*60*1000

class UpdateUI:
    def __init__(self,app,frame):
        self.app=app;self.queue=queue.Queue();self.checking=False
        self.frozen=getattr(sys,'frozen',False)
        self.available=None;self.attempted=set();self.failed_version=failed_update();self.progress_window=None;self.progress_view=None
        self.button=ttk.Button(frame,text='Check for updates',command=lambda:self.check(True))
        self.button.pack(side='right',padx=6)
        app.root.after(200,self.poll)
        if self.frozen:app.root.after(CHECK_INTERVAL_MS,self.periodic_check)

    @staticmethod
    def present(callback,*args,**kwargs):
        # Optional update widgets must never control install ownership.
        try:callback(*args,**kwargs)
        except Exception:diagnostic('Update presentation failed',exc_info=True)

    def channel_changed(self):
        self.available=None;self.attempted.clear()
        if not self.checking:self.button.configure(text='Check for updates',state='normal',command=lambda:self.check(True))
        self.check(True)

    def periodic_check(self):
        self.check(False)
        self.app.root.after(CHECK_INTERVAL_MS,self.periodic_check)

    def check(self,manual):
        if self.checking or self.app.update_busy:return
        if not self.frozen:
            if manual:messagebox.showinfo('Updates','Automatic installation is available in the portable Windows build.',parent=self.app.root)
            return
        requested_channel=load_update_channel()
        self.checking=True;self.present(self.button.configure,text='Checking…',state='disabled')
        def work():
            try:self.queue.put(('checked',(requested_channel,check_release(requested_channel)),manual))
            except Exception as e:self.queue.put(('error',(requested_channel,str(e)),manual))
        try:threading.Thread(target=work,daemon=True,name='UpdateCheck').start()
        except Exception as e:self.queue.put(('error',(requested_channel,'Could not start update check: '+str(e)),manual))

    def idle(self):
        a=self.app
        if getattr(getattr(a,'capture_test_panel',None),'busy',False) is True:return False
        if getattr(a,'diagnostic_export_busy',False) is True:return False
        if getattr(getattr(a,'item_library_page',None),'installing',False) is True:return False
        lock=getattr(a,'archive_backup_lock',None)
        if lock is not None and lock.locked():return False
        if a.running or a.pending or a.selecting or a.closing or a.update_busy or getattr(a,'reset_request',None) is not None:return False
        tabs=getattr(a,'tabs',None)
        if isinstance(tabs,ttk.Notebook) and tabs.select()!=str(a.pages['dashboard']):return False
        # Do not restart while reviewing OCR, editing settings, exporting a file,
        # or interacting with another tracker dialog.
        try:
            if a.root.grab_current() is not None:return False
            if any(isinstance(w,tk.Toplevel) and w.winfo_exists() and w.winfo_viewable() for w in a.root.winfo_children()):return False
        except tk.TclError:return False
        return True

    def show_available(self):
        if not self.available:return
        v=self.available['version']
        if self.available.get('switching'):
            self.button.configure(text=f"Switch to {self.available['channel'].title()} v{v}",state='normal',command=self.manual_offer);return
        label=f'Retry update v{v}' if v==self.failed_version or v in self.attempted else f'Update v{v} available'
        self.button.configure(text=label,state='normal',command=self.manual_offer)

    def manual_offer(self):
        if not self.available:return self.check(True)
        if not self.idle():
            messagebox.showinfo('Update available','Stop tracking, finish queued OCR, return to Dashboard and close other tracker windows before installing.',parent=self.app.root)
            return
        info=self.available
        if messagebox.askyesno('Tracker update',
            f"Version {info['version']} ({info.get('channel',BUILD_CHANNEL).title()}) is available.\n\n{info['notes']}\n\n{download_offer(info)}\n\nDownload, verify and install? The tracker will restart and retain a backup.",
            parent=self.app.root):
            # A nested Tk dialog can process a newer offer or a channel
            # change before the user confirms. Do not install the old offer.
            if self.checking or self.available is not info or (
                    info.get('channel') is not None and info['channel']!=load_update_channel()):
                self.app.status.set('Update offer changed — review the current offer before installing.')
                return
            self.begin_install(info)

    def maybe_auto_install(self):
        info=self.available
        if (not info or info.get('switching') or self.checking or not self.app.auto_update or not self.idle()
                or info['version'] in self.attempted or info['version']==self.failed_version):
            return
        self.begin_install(info)

    def begin_install(self,info):
        if not self.idle():return
        version=info['version']
        # Limit unattended attempts to once per version per process, including
        # failures to save. Manual retry is always available.
        self.attempted.add(version)
        if not self.app.save_session():
            self.show_available();return
        self.app.update_busy=True
        self.present(self.button.configure,text=f'Downloading v{version}…',state='disabled')
        self.present(self.app.start_btn.configure,state='disabled')
        self.present(self.app.status.set,f'Updating to v{version} — verifying download; the tracker will restart.')
        try:
            self.progress_window=tk.Toplevel(self.app.root);self.progress_window.title('L2 Legacy Tracker — updating');self.progress_window.resizable(False,False);self.progress_window.transient(self.app.root)
            self.progress_window.protocol('WM_DELETE_WINDOW',lambda:None)
            self.progress_view=UpdateView(self.progress_window,version);self.progress_view.pack(fill='both',expand=True);self.progress_view.stage('Preparing update…')
        except Exception as exc:
            # Do not start an unattended replacement when the progress
            # window cannot be constructed. Reset the busy guard first.
            self.fail('Could not open update window: '+str(exc));return
        root=Path(sys.executable).resolve().parent
        def work():
            try:self.queue.put(('staged',(root,stage_update(info,root,lambda msg:self.queue.put(('progress',msg,False)),lambda n,total:self.queue.put(('bytes',(n,total),False))),version,info.get('channel',BUILD_CHANNEL)),True))
            except HTTPError as e:
                # Older experimental offers may disappear under the release
                # retention policy while an application remains open.
                kind='offer_expired' if e.code in (404,410) else 'install_error'
                self.queue.put((kind,str(e),True))
            except Exception as e:self.queue.put(('install_error',update_failure_detail(e),True))
        try:threading.Thread(target=work,daemon=True,name='UpdateInstall').start()
        except Exception as e:self.queue.put(('install_error','Could not start update download: '+str(e),True))

    def reset(self):
        window=getattr(self,'progress_window',None)
        self.progress_window=None;self.progress_view=None
        self.app.update_busy=False
        if window is not None:self.present(window.destroy)
        self.present(self.app.start_btn.configure,state='normal')
        self.present(self.button.configure,text='Check for updates',state='normal',command=lambda:self.check(True))
        self.present(self.show_available)

    def fail(self,error):
        self.reset()
        self.present(self.app.status.set,'Update failed — current tracker preserved. Use the update button to retry.')
        self.present(self.app.append,f'WARNING: Update failed: {error}')
        self.present(messagebox.showwarning,'Update not installed',f'{error}\n\nThe current tracker remains installed. Use the update button to retry.',parent=self.app.root)

    def poll(self):
        try:
            while True:
                kind,payload,manual=self.queue.get_nowait()
                if kind in ('checked','error'):
                    self.checking=False
                    self.button.configure(text='Check for updates',state='normal',command=lambda:self.check(True))
                    requested_channel,payload=payload
                    if requested_channel!=load_update_channel():
                        self.available=None;self.check(True);continue
                    if kind=='error':
                        if manual:messagebox.showwarning('Update check',payload,parent=self.app.root)
                        self.show_available()
                    elif payload and payload.get('channel',load_update_channel())!=load_update_channel():
                        self.available=None;self.check(True)
                    elif payload:
                        self.available=payload;self.show_available()
                        if manual and not self.app.auto_update and not payload.get('switching'):self.manual_offer()
                    else:
                        self.available=None
                        if manual:messagebox.showinfo('Updates','No eligible release is available for the selected channel.',parent=self.app.root)
                elif kind=='progress':
                    self.present(self.app.status.set,payload)
                    if self.progress_view:self.present(self.progress_view.stage,payload)
                    self.present(self.app.append,'UPDATE: '+payload)
                elif kind=='bytes':
                    if self.progress_view:self.present(self.progress_view.bytes,*payload)
                elif kind=='install_error':
                    self.fail(payload)
                elif kind=='offer_expired':
                    self.available=None
                    self.fail(payload)
                    self.present(self.app.status.set,'Update package no longer available — check for updates again.')
                elif kind=='staged':
                    root,staging,version,channel=payload
                    try:
                        if not self.app.save_session():raise RuntimeError('Session could not be saved')
                        if channel!=load_update_channel():
                            self.available=None
                            raise ValueError('Update channel changed. Check for updates again.')
                        if self.progress_view:self.present(self.progress_view.stage,'Installing verified update…')
                        launch_helper(root,staging,version,channel)
                    except Exception as e:
                        shutil.rmtree(staging,ignore_errors=True);self.fail(update_failure_detail(e));continue
                    try:
                        if self.app.hud:self.app.hud.close()
                    finally:self.app.root.destroy()
                    return
        except queue.Empty:pass
        self.maybe_auto_install()
        self.app.root.after(200,self.poll)
