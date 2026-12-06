"""Run startup release check before constructing the tracker UI."""
import queue,sys,threading,shutil
from pathlib import Path
from urllib.error import HTTPError
from version import VERSION,BUILD_CHANNEL
from preferences import load_auto_update,failed_update,load_update_channel
from updater import check_release,stage_update,launch_helper,prune_backups,update_failure_detail
from diagnostics import diagnostic
from performance_stats import performance
from updater_view import UpdateView,download_offer

class StartupUpdater:
    def __init__(self,root,open_tracker):
        self.root=root;self.open_tracker=open_tracker;self.q=queue.Queue()
        self.state='checking';self.info=None;self.poll_job=None
        self.root.title('L2 Legacy Tracker — checking updates')
        self.root.resizable(False,False)
        self.view=UpdateView(root,VERSION);self.view.pack(fill='both',expand=True)
        self.view.stage('Checking for updates…')
        self.view.actions([('Continue without checking',self.continue_tracker)])
        root.protocol('WM_DELETE_WINDOW',self.close)
        try:threading.Thread(target=self.check,daemon=True,name='StartupUpdateCheck').start()
        except Exception as e:self.q.put(('error','Could not start update check: '+str(e)))
        self.poll_job=root.after(75,self.poll)
    def check(self):
        # Also clean accumulated backups on an ordinary launch, including
        # installations first upgraded by an older helper. Never touch them
        # during the post-update startup health check.
        if getattr(sys,'frozen',False):
            try:
                removed,warnings=prune_backups(Path(sys.executable).resolve().parent)
                if removed or warnings:diagnostic('Backup cleanup: removed=%s warnings=%s',len(removed),warnings)
            except Exception:diagnostic('Backup cleanup failed',exc_info=True)
        try:
            with performance.timed('startup_update_check'):
                result=check_release()
            self.q.put(('checked',result))
        except Exception as e:self.q.put(('error',str(e)))
    def continue_tracker(self):
        if self.state in ('installing','handoff','closed'):return
        self.state='closed'
        if self.poll_job is not None:self.root.after_cancel(self.poll_job);self.poll_job=None
        self.view.destroy();self.root.resizable(True,True)
        self.open_tracker()
    def close(self):
        if self.state in ('installing','handoff'):return
        self.state='closed';self.root.destroy()
    def install(self):
        if self.state!='offer' or not self.info:return
        self.state='installing';self.view.actions([])
        info=self.info;root=Path(sys.executable).resolve().parent
        self.view.version.set(f"v{VERSION} → v{info['version']}")
        self.view.stage('Preparing update…')
        def work():
            try:
                staging=stage_update(info,root,lambda msg:self.q.put(('stage',msg)),lambda n,total:self.q.put(('bytes',(n,total))))
                self.q.put(('staged',(root,staging,info['version'],info.get('channel',BUILD_CHANNEL))))
            except HTTPError as e:
                message='This release package is no longer available. Open the tracker and check for updates again.' if e.code in (404,410) else str(e)
                self.q.put(('error',message))
            except Exception as e:self.q.put(('error',update_failure_detail(e)))
        try:threading.Thread(target=work,daemon=True,name='StartupUpdateInstall').start()
        except Exception as e:self.q.put(('error','Could not start update download: '+str(e)))
    def offer(self,info):
        self.info=info;self.state='offer'
        self.view.complete(f"Version {info['version']} ({info.get('channel',BUILD_CHANNEL).title()}) available." )
        self.view.detail.set(download_offer(info))
        if load_auto_update() and not info.get('switching') and info['version']!=failed_update():self.install()
        else:self.view.actions([('Install update',self.install),('Open tracker',self.continue_tracker)])
    def poll(self):
        self.poll_job=None
        if self.state=='closed':return
        try:
            while True:
                kind,value=self.q.get_nowait()
                if kind=='checked' and self.state=='checking':
                    if value:self.offer(value)
                    else:
                        self.view.complete('You are up to date.');self.state='ready'
                        self.root.after(350,self.continue_tracker)
                elif kind=='stage':self.view.stage(value)
                elif kind=='bytes':self.view.bytes(*value)
                elif kind=='error':
                    self.state='error';self.view.error(value)
                    self.view.actions([('Open tracker',self.continue_tracker)])
                elif kind=='staged':
                    root,staging,version,channel=value
                    self.state='handoff';self.view.stage('Installing verified update…')
                    try:
                        if channel!=load_update_channel():raise ValueError('Update channel changed. Open the tracker and check again.')
                        launch_helper(root,staging,version,channel)
                    except Exception as e:
                        shutil.rmtree(staging,ignore_errors=True)
                        self.state='error';self.view.error(update_failure_detail(e));self.view.actions([('Open tracker',self.continue_tracker)])
                    else:
                        self.root.destroy();return
        except queue.Empty:pass
        if self.state!='closed':self.poll_job=self.root.after(75,self.poll)
