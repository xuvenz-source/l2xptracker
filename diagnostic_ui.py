"""Settings diagnostic actions, separate from the tracker lifecycle."""
import os
import time
import threading
import queue
from contextlib import contextmanager
from pathlib import Path
import tkinter as tk
from tkinter import messagebox,filedialog,ttk
import pytesseract
import settings
from experimental_tahoma import report as tahoma_report
from performance_stats import performance
from diagnostics import diagnostic
from managed_backups import daily_backup
from ocr_evidence import evidence_directory,evidence_directory_path
from preferences import save_ocr_evidence
from workspace_widgets import ResponsiveFields,wrapped_label

DIAGNOSTIC_RANGES=('All retained','5 minutes','15 minutes','30 minutes')
RECENT_MINUTES={'5 minutes':5,'15 minutes':15,'30 minutes':30}

@contextmanager
def diagnostic_memory(operation):
    """Measure working set around optional diagnostic stages, including dialogs.

    These are endpoint observations, not peak allocation or leak detection.
    The memory query must never interfere with the export.
    """
    from status_telemetry import working_set,gui_resources
    def sample():
        try:ram=working_set()
        except Exception:ram=None
        try:
            handles=gui_resources()
            gdi,user=handles
            gdi=gdi if type(gdi) is int and gdi>=0 else None
            user=user if type(user) is int and user>=0 else None
        except Exception:gdi=user=None
        return ram,gdi,user
    before=sample()
    try:
        with performance.timed(operation):yield
    finally:
        after=sample()
        diagnostic('Diagnostic stage %s: working set before=%s after=%s bytes; GDI before=%s after=%s; USER before=%s after=%s',operation,before[0],after[0],before[1],after[1],before[2],after[2])


class DiagnosticActions:
    def diagnostic_collection_requested(self,*,target=False):
        if hasattr(self,'diagnostics_enabled'):return self.diagnostics_enabled
        # Compatibility with existing callers and lifecycle test fixtures.
        choice=getattr(self,'target_evidence_var' if target else 'ocr_evidence_var',None)
        return bool(choice is not None and choice.get())

    def unified_diagnostic_export_controls(self,parent):
        if not hasattr(self,'snapshot_window'):
            self.snapshot_window=tk.StringVar(master=self.root,value='All retained')
        row=ttk.Frame(parent)
        fields=ResponsiveFields(row);fields.pack(fill='x',pady=(0,4))
        fields.add('Export range:',ttk.Combobox(fields,textvariable=self.snapshot_window,
                   values=DIAGNOSTIC_RANGES,state='readonly',width=15))
        self.diagnostic_export_button=ttk.Button(row,text='Export diagnostics',
                    command=self.export_diagnostics,style='Primary.TButton')
        self.diagnostic_export_button.pack(anchor='w')
        if not hasattr(self,'diagnostic_export_status'):
            self.diagnostic_export_status=tk.StringVar(master=self.root,value='')
        wrapped_label(row,textvariable=self.diagnostic_export_status,limit=650).pack(fill='x',pady=(4,0))
        self.sync_diagnostic_export_control()
        return row

    def sync_diagnostic_export_control(self):
        button=getattr(self,'diagnostic_export_button',None)
        if button is None:return
        try:
            if button.winfo_exists():
                state='disabled' if getattr(self,'diagnostic_export_busy',False) else '!disabled'
                if not button.instate([state]):button.state([state])
        except tk.TclError:pass

    def export_diagnostics(self):
        selected=self.snapshot_window.get()
        if selected in RECENT_MINUTES:self.export_evidence_snapshot()
        elif selected=='All retained':self.export_diagnostic_bundle()
        else:messagebox.showwarning('Diagnostics','Choose an export range first.',parent=self.root)

    def change_diagnostics_preference(self):
        """Apply a single collection policy only when session workers are idle."""
        enabled=bool(self.diagnostics_var.get())
        previous=self.diagnostics_enabled
        if self.running or self.pending or getattr(self,'diagnostic_export_busy',False):
            self.diagnostics_var.set(previous)
            messagebox.showinfo('Diagnostics','Stop tracking and finish any diagnostic export before changing collection.',parent=self.root)
            return
        if enabled==previous:return
        if enabled and not messagebox.askokcancel('Collect diagnostics',
                'Record bounded chat images, HP/MP masks, CPU and memory data, and calibrated target-frame images when supported? Images may contain player names. Files stay local; nothing is uploaded automatically.',parent=self.root):
            self.diagnostics_var.set(previous);return
        # Consent dialogs can run nested Tk events. Recheck worker state.
        if self.running or self.pending or getattr(self,'closing',False) or getattr(self,'update_busy',False) or getattr(self,'diagnostic_export_busy',False):
            self.diagnostics_var.set(previous);return
        from preferences import save_diagnostics
        try:save_diagnostics(enabled)
        except OSError:
            self.diagnostics_var.set(previous)
            messagebox.showwarning('Diagnostics','Could not save the collection preference. The previous choice is unchanged.',parent=self.root)
            return
        self.diagnostics_enabled=enabled
        self.resource_monitor.enable(enabled)
        self.resource_summary.set('Recording — collecting samples…' if enabled else 'Recording disabled; previously captured samples retained.')

    def diagnostic_bundle_payload(self):
        from diagnostic_bundle import prepare_bundle
        evidence=getattr(self,'ocr_evidence',None)
        start=time.perf_counter()
        metadata=self.ocr_evidence_metadata() if evidence is not None else {}
        metadata_ms=(time.perf_counter()-start)*1000
        start=time.perf_counter()
        report=self.build_tahoma_report(include_resources=False)
        report_ms=(time.perf_counter()-start)*1000
        sampler=getattr(self,'target_evidence_sampler',None)
        return prepare_bundle(evidence,getattr(self,'resource_monitor',None),metadata,report,
            target_evidence=sampler.evidence if sampler is not None else None,
            _ui_stages={'metadata_ms':metadata_ms,'recognition_report_ms':report_ms})

    def diagnostic_session_replacement_allowed(self):
        """Never silently discard evidence after a failed automatic save."""
        if not getattr(self,'_diagnostic_save_failed',False):return True
        if getattr(self,'diagnostic_export_busy',False):
            messagebox.showinfo('Diagnostics','Finish the diagnostic export first.',parent=self.root)
            return False
        return messagebox.askyesno('Unsaved diagnostics',
            'The automatic diagnostic bundle was not saved. Use Export diagnostics with All retained selected to retry. Continue without saving the retained evidence?',parent=self.root)

    def acknowledge_full_diagnostic_save(self,path,evidence,run_id):
        """Only a successful full save of the same stopped collection clears a failed stop."""
        if (getattr(self,'_diagnostic_save_failed',False) and not self.running and not self.pending
                and evidence is getattr(self,'ocr_evidence',None) and run_id==getattr(self,'run_id',None)):
            self.ocr_evidence_saved=path
            self._diagnostic_save_failed=False

    def finalize_diagnostic_collection(self):
        """Save one complete local bundle when opted-in session workers finish.

        The existing session finalization contract is preserved: failure
        must not prevent history saving, and a reset must not erase evidence.
        """
        if self.running or self.pending:return True
        if getattr(self,'ocr_evidence_saved',None):return True
        self.ocr_evidence_note=None
        if not self.diagnostics_enabled:return True
        if getattr(self,'ocr_evidence',None) is None:return True
        try:
            from diagnostic_bundle import write_bundle
            with diagnostic_memory('diagnostic_bundle_prepare'):prepared=self.diagnostic_bundle_payload()
            with diagnostic_memory('diagnostic_bundle'):
                self.ocr_evidence_saved,_=write_bundle(evidence_directory(),prepared)
            self._diagnostic_save_failed=False
        except Exception as exc:
            self._diagnostic_save_failed=True
            if isinstance(exc,OSError):self._diagnostic_choose_folder=True
            diagnostic('Automatic diagnostic bundle save failed',exc_info=True)
            messagebox.showwarning('Diagnostics','Automatic diagnostic export failed. Use Export diagnostics before starting another session or closing.',parent=self.root)
            return False
        return True

    def change_resource_monitor(self):
        monitor=self.resource_monitor
        monitor.enable(self.resource_monitor_var.get())
        self.resource_summary.set('Recording — collecting samples…' if monitor.enabled else 'Recording disabled; captured samples retained.')
        try:
            from preferences import write_preference
            write_preference('resource_monitor_opt_in',monitor.enabled)
        except OSError:
            messagebox.showwarning('Resource diagnostics','Choice applies to this launch, but could not be saved.',parent=self.root)
        if not monitor.enabled:self.save_resource_diagnostics()

    def save_resource_diagnostics(self):
        if hasattr(self,'diagnostics_enabled'):return # unified stop bundle replaces separate resource files
        monitor=getattr(self,'resource_monitor',None)
        if monitor is None or not monitor.count:return
        # Never let optional diagnostics prevent saving sessions or closing.
        try:
            with performance.timed('resource_export'):monitor.save(evidence_directory()/'l2-resource-diagnostics.json')
        except Exception:
            diagnostic('Automatic resource diagnostics export failed',exc_info=True)
            self.lifecycle_ui(self.resource_summary.set,'Automatic resource export failed — export manually in Advanced settings.')

    def export_resource_diagnostics(self):
        if not self.diagnostic_export_available():return
        monitor=self.resource_monitor
        if not monitor.count:
            messagebox.showinfo('Resource diagnostics','Enable recording and allow samples to accumulate first.',parent=self.root);return
        with diagnostic_memory('resource_export_dialog'):
            path=filedialog.asksaveasfilename(parent=self.root,defaultextension='.json',filetypes=[('JSON','*.json')],initialdir=self.diagnostic_initial_dir(),initialfile='l2-resource-diagnostics.json')
        if not path or not self.diagnostic_export_available():return
        if monitor is not getattr(self,'resource_monitor',None) or not monitor.count:
            messagebox.showinfo('Resource diagnostics','Recording changed while selecting the file. Please export again.',parent=self.root);return
        try:
            from diagnostic_json import write_prepared_report
            with diagnostic_memory('resource_export_prepare'):prepared=monitor.report()
            self.start_manual_diagnostic_export('Resource diagnostics','resource_export',write_prepared_report,path,prepared)
        except Exception as e:messagebox.showerror('Resource diagnostics',str(e),parent=self.root)

    def export_tahoma_report(self):
        if not self.diagnostic_export_available():return
        with diagnostic_memory('tahoma_export_dialog'):
            path=filedialog.asksaveasfilename(parent=self.root,defaultextension='.json',filetypes=[('JSON','*.json')],initialdir=self.diagnostic_initial_dir(),initialfile='l2-tahoma-diagnostics.json')
        if not path or not self.diagnostic_export_available():return
        try:
            from diagnostic_json import write_prepared_report
            with diagnostic_memory('tahoma_export_prepare'):prepared=self.build_tahoma_report()
            self.start_manual_diagnostic_export('Tahoma diagnostics','tahoma_export',write_prepared_report,path,prepared)
        except Exception as e:messagebox.showerror('Tahoma diagnostics',str(e),parent=self.root)
    def build_tahoma_report(self,include_resources=True):
        from ornate_globe import cache_summary,move_bar_cache_summary,glass_reflection_cache_summary,liquid_scanline_cache_summary,liquid_wave_cache_summary
        from vital_globes import paint_cache_summary,circle_geometry_cache_summary
        from chat_style import palette_cache_summary
        from status_telemetry import working_set
        report=tahoma_report();report['performance']=performance.report()
        native=getattr(self,'native_chat_report',None)
        if isinstance(native,dict):
            report['native_chat_session']=native
            try:
                from native_target_reward_audit import completed_audit
                if native.get('report_phase')!='live':
                    audit=completed_audit(self)
                    if audit is not None:report['native_target_reward_audit']=audit
            except Exception:
                report['native_target_reward_audit']={'status':'audit_error'}
        evidence=getattr(self,'ocr_evidence',None)
        if evidence is not None and hasattr(evidence,'alignment_report'):
            report['chat_alignment']=evidence.alignment_report()
        audit=getattr(evidence,'consumable_overlap',None)
        if audit is not None:report['consumable_overlap_shadow']=audit.report()
        flow=getattr(evidence,'consumable_flow',None)
        if flow is not None:report['consumable_flow']=flow.report()
        trace=getattr(evidence,'consumable_transition_trace',None)
        if trace is not None:report['consumable_transition_trace']=trace.report()
        from vital_digits import native_cache_summary
        from chat_native import digit_cache_summary
        report['vital_native_mask_cache']=native_cache_summary()
        report['native_reward_digit_index_cache']=digit_cache_summary()
        vital=getattr(getattr(self,'player',None),'vital_monitor',None)
        if vital is not None:
            misses=vital.native_miss_report()
            report['vital_scheduler']=vital.scheduler_report()
            if misses['bars'] or misses.get('missing_fill') or misses.get('success_controls'):
                report['vital_native_misses']=misses
        report['application_resources']=dict(scope='Current tracker process; excludes OCR subprocesses. Cache counts are not byte estimates.',working_set_bytes=working_set(),globe_caches=cache_summary(),
            globe_move_toolbar_cache=move_bar_cache_summary(),globe_glass_reflection_cache=glass_reflection_cache_summary(),
            globe_liquid_scanline_cache=liquid_scanline_cache_summary(),
            globe_liquid_wave_cache=liquid_wave_cache_summary(),classic_globe_geometry_cache=circle_geometry_cache_summary(),
            classic_globe_paint_cache=paint_cache_summary(),
            capture_palette_caches=palette_cache_summary())
        sampler=getattr(self,'target_evidence_sampler',None)
        setup=getattr(self,'target_evidence_setup',None)
        if setup is not None or sampler is not None:
            from target_evidence_sampler import target_sampler_report
            report['target_evidence']=target_sampler_report(sampler,setup or 'configured')
        monitor=getattr(self,'resource_monitor',None)
        if include_resources and monitor is not None and monitor.count:report['resource_monitor']=monitor.report()
        return report

    def diagnostic_export_available(self):
        if getattr(self,'diagnostic_export_busy',False):
            messagebox.showinfo('Diagnostics','A diagnostic operation is already running.',parent=self.root);return False
        if getattr(self,'closing',False) or getattr(self,'update_busy',False):
            messagebox.showinfo('Diagnostics','Finish closing or updating before exporting diagnostics.',parent=self.root);return False
        return True

    def diagnostic_export_state(self,text):
        self.sync_diagnostic_export_control()
        variable=getattr(self,'diagnostic_export_status',None)
        if variable is not None:
            try:variable.set(text)
            except Exception:diagnostic('Diagnostic status display failed',exc_info=True)

    def recover_diagnostic_poll(self):
        """Main UI heartbeat fallback if a completion poll cannot reschedule."""
        poll=getattr(self,'_diagnostic_poll_recovery',None)
        if poll is not None:
            self._diagnostic_poll_recovery=None
            poll()

    def start_manual_diagnostic_export(self,title,operation,writer,path,prepared):
        # The fixed automatic resource report can also be chosen manually.
        # Keep that one destination serialized on the UI thread so a newer
        # automatic checkpoint cannot be overwritten by an older worker.
        if not self.diagnostic_export_available():return
        try:folder=evidence_directory()
        except OSError:folder=evidence_directory_path()
        automatic=folder/'l2-resource-diagnostics.json'
        if Path(path).resolve()==automatic.resolve():
            with diagnostic_memory(operation):saved,_=writer(path,prepared)
            messagebox.showinfo(title,'Saved '+str(saved),parent=self.root)
            return
        self.start_diagnostic_export(title,operation,writer,path,prepared,'')

    def start_diagnostic_task(self,title,operation,task,complete,status,*,on_failure=None):
        """Run one diagnostic filesystem task; return whether the worker started."""
        if not self.diagnostic_export_available():return False
        result=queue.Queue(maxsize=1)
        self.diagnostic_export_busy=True
        self.diagnostic_export_state(status)
        def work():
            try:
                with diagnostic_memory(operation):value=task()
                result.put((True,value))
            except Exception as exc:
                diagnostic('%s failed',title,exc_info=True)
                result.put((False,(str(exc),isinstance(exc,OSError))))
        def poll():
            if getattr(self,'_diagnostic_poll',None) is not poll:return
            try:ok,value=result.get_nowait()
            except queue.Empty:
                try:self.root.after(100,poll)
                except Exception:
                    diagnostic('Diagnostic completion poll scheduling failed',exc_info=True)
                    # Keep the writer busy and let the main heartbeat retry.
                    self._diagnostic_poll_recovery=poll
                return
            self._diagnostic_poll=None
            self._diagnostic_poll_recovery=None
            self.diagnostic_export_busy=False
            self.sync_diagnostic_export_control()
            try:
                if ok:complete(value)
                else:
                    message,filesystem_error=value
                    if on_failure is not None:message=on_failure(message,filesystem_error)
                    self.diagnostic_export_state('Diagnostic operation failed — retry.')
                    with diagnostic_memory('diagnostic_export_complete_dialog'):
                        messagebox.showerror(title,message,parent=self.root)
            except Exception:
                # The operation already completed. Never strand the busy
                # flag or re-run a successful writer for a dialog failure.
                diagnostic('Diagnostic completion display failed',exc_info=True)
        self._diagnostic_poll=poll
        self._diagnostic_poll_recovery=None
        try:
            # Establish a UI completion route before launching disk work.
            self.root.after(100,poll)
            threading.Thread(target=work,daemon=True,name='DiagnosticExport').start()
        except Exception as exc:
            self._diagnostic_poll=None
            self._diagnostic_poll_recovery=None
            self.diagnostic_export_busy=False
            self.diagnostic_export_state('Diagnostic operation failed — retry.')
            diagnostic('Could not start diagnostic worker or completion poll',exc_info=True)
            try:messagebox.showerror(title,str(exc),parent=self.root)
            except Exception:diagnostic('Diagnostic startup error display failed',exc_info=True)
            return False
        return True

    def start_diagnostic_export(self,title,operation,writer,directory,prepared,success_note,*,on_saved=None):
        bundle=operation in ('diagnostic_bundle','evidence_snapshot')
        def failure(message,filesystem_error):
            if bundle and filesystem_error:
                self._diagnostic_choose_folder=True
                return message+'\n\nExport diagnostics again to choose another local folder.'
            return message
        def complete(value):
            path,counts=value
            if bundle:self._diagnostic_choose_folder=False
            if on_saved is not None:on_saved(path)
            self.diagnostic_export_state('Diagnostic export saved.')
            if counts is None:message='Saved '+str(path)
            else:
                description=f"{counts['ocr_rows']} OCR rows and {counts['resource_samples']} resource samples"
                if 'vital_observations' in counts:
                    description=f"{counts['ocr_rows']} OCR rows, {counts['resource_samples']} resource samples and {counts['vital_observations']} HP/MP observations"
                if 'target_samples' in counts:description+=f" and {counts['target_samples']} target crops"
                message=f"Saved {description}.\n\n{path}\n\n{success_note}"
            with diagnostic_memory('diagnostic_export_complete_dialog'):
                messagebox.showinfo(title,message,parent=self.root)
        self.start_diagnostic_task(title,operation,lambda:writer(directory,prepared),complete,'Saving diagnostics…',on_failure=failure)

    def manual_bundle_directory(self):
        """Normally use the automatic folder; allow recovery elsewhere."""
        if not getattr(self,'_diagnostic_choose_folder',False):
            try:
                directory=evidence_directory()
                # An empty probe checks creation permission, not free space.
                import tempfile
                with tempfile.TemporaryFile(dir=directory):pass
                return directory
            except OSError:
                self._diagnostic_choose_folder=True
        # A previous real write may have failed despite a successful probe.
        # Keep asking until a complete export succeeds, including cancellation.
        with diagnostic_memory('diagnostic_export_dialog'):
            selected=filedialog.askdirectory(parent=self.root,title='Choose a writable diagnostic export folder',mustexist=True)
        if not selected:return None
        return Path(selected)

    def export_diagnostic_bundle(self):
        from diagnostic_bundle import write_bundle
        if not self.diagnostic_export_available():return
        with diagnostic_memory('diagnostic_bundle_confirm'):
            confirmed=messagebox.askokcancel('Full diagnostic bundle',
            'Save all currently retained OCR evidence, the latest queued chat crop, any retained HP/MP threshold masks and opt-in target crops, and full recognition/resource diagnostics to the local diagnostics folder? Game chat and target images may contain player names. No session archive, preferences file or automatic upload is included. Review before sharing.',parent=self.root)
        if not confirmed or not self.diagnostic_export_available():return
        try:
            directory=self.manual_bundle_directory()
            if directory is None or not self.diagnostic_export_available():return
            with diagnostic_memory('diagnostic_bundle_prepare'):
                prepared=self.diagnostic_bundle_payload()
            extra={}
            if getattr(self,'_diagnostic_save_failed',False) and not self.running and not self.pending:
                evidence=getattr(self,'ocr_evidence',None);run_id=getattr(self,'run_id',None)
                extra['on_saved']=lambda path:self.acknowledge_full_diagnostic_save(path,evidence,run_id)
            self.start_diagnostic_export('Full diagnostic bundle','diagnostic_bundle',write_bundle,directory,prepared,'Full reports and retained evidence are unchanged.',**extra)
        except Exception as exc:
            diagnostic('Full diagnostic bundle preparation failed',exc_info=True)
            messagebox.showerror('Full diagnostic bundle',str(exc),parent=self.root)

    def check_ocr_runtime(self):
        """Validate on session start and retain the successful version for exports."""
        command=pytesseract.pytesseract.tesseract_cmd
        version=str(pytesseract.get_tesseract_version())
        self._evidence_ocr_version=(command,version)
        return version

    def ocr_evidence_metadata(self):
        metadata=dict(colours=getattr(self,'session_colours',None),pitch=getattr(self,'session_pitch',None),templates=getattr(self,'session_templates',False))
        # The runtime is fixed within a normal launch. Avoid spawning
        # another version subprocess on the UI thread for every export.
        # A different command or failed query must still be checked again.
        command=pytesseract.pytesseract.tesseract_cmd
        cached=getattr(self,'_evidence_ocr_version',None)
        if cached is not None and cached[0]==command:
            metadata['tesseract']=cached[1]
        else:
            try:
                metadata['tesseract']=self.check_ocr_runtime()
            except Exception:metadata['tesseract']='unavailable'
        return metadata

    def change_ocr_evidence_preference(self):
        try:save_ocr_evidence(self.ocr_evidence_var.get())
        except OSError:
            diagnostic('OCR evidence preference save failed',exc_info=True)
            messagebox.showwarning('OCR evidence','The choice applies to this launch, but could not be saved. Check the setting again after restarting.',parent=self.root)

    def finalize_ocr_evidence(self):
        """Called on the UI thread only after both session workers drain."""
        if hasattr(self,'diagnostics_enabled'):return self.finalize_diagnostic_collection()
        if getattr(self,'running',False) or getattr(self,'pending',0):return True
        self.ocr_evidence_note=None
        data=getattr(self,'ocr_evidence',None)
        if getattr(self,'ocr_evidence_saved',None):return True
        choice=getattr(self,'ocr_evidence_var',None)
        enabled=choice is not None and choice.get()
        if data is None:
            if enabled:self.ocr_evidence_note='OCR evidence was not started for this session; enable it before starting.'
        elif not enabled:self.ocr_evidence_note='Automatic OCR evidence export disabled at stop.'
        elif not any(data.count()):self.ocr_evidence_note='No eligible OCR evidence samples were collected.'
        if self.ocr_evidence_note:
            diagnostic('%s',self.ocr_evidence_note)
            return True
        if data is None:return True
        try:
            self.ocr_evidence_saved=data.export_automatic(evidence_directory(),self.ocr_evidence_metadata())
        except Exception:
            diagnostic('Automatic OCR evidence export failed',exc_info=True)
            messagebox.showwarning('OCR evidence','Automatic evidence save failed. Use Export OCR evidence to save manually before starting another session or closing.',parent=self.root)
            return False
        return True

    def open_ocr_diagnostics(self):
        self.open_diagnostic_folder()

    def diagnostic_initial_dir(self):
        # Manual exports default to the same location as automatic exports,
        # but a read-only portable install can still choose another folder.
        try:return str(evidence_directory())
        except OSError:return None

    def clear_outdated_diagnostics(self):
        from diagnostic_cleanup import cleanup_candidates,remove_confirmed,RETENTION_DAYS
        if not self.diagnostic_export_available():return
        title='Clean up diagnostics'
        try:directory=evidence_directory()
        except (OSError,ValueError) as exc:
            messagebox.showwarning(title,str(exc),parent=self.root);return

        def finish(value):
            removed,skipped=value
            self.diagnostic_export_state('Diagnostic cleanup complete.')
            messagebox.showinfo(title,f'Deleted {len(removed)} old diagnostic ZIPs. Kept {len(skipped)} changed, unavailable or protected candidates.',parent=self.root)

        def preview(candidates):
            self.diagnostic_export_state('Diagnostic cleanup preview ready.')
            if not candidates:
                self.diagnostic_export_state('No outdated diagnostics eligible.')
                messagebox.showinfo(title,f'No eligible diagnostic ZIPs older than {RETENTION_DAYS} days. The newest export of each type is kept.',parent=self.root)
                return
            size=sum(e.size for e in candidates)/1048576
            # Tk's modal dialog runs a nested event loop. Retain the same
            # lifecycle guard while consent is pending, then release it on
            # every exit before optionally launching the removal worker.
            self.diagnostic_export_busy=True
            try:
                confirmed=messagebox.askyesno(title,
                    f'Permanently delete {len(candidates)} generated diagnostic ZIPs older than {RETENTION_DAYS} days ({size:.2f} MiB)?\n\nFolder: {directory}\n\nThe newest recognised ZIP of each type, recent or modified files, unrecognised archives, manually named exports, session history and application logs are kept. Copy any evidence you still need before continuing.',parent=self.root)
            finally:self.diagnostic_export_busy=False
            if not confirmed:
                self.diagnostic_export_state('Diagnostic cleanup cancelled.')
                return
            # Recheck lifecycle state before launching fresh identity validation.
            self.start_diagnostic_task(title,'diagnostic_cleanup_remove',
                lambda:remove_confirmed(directory,candidates),finish,'Removing confirmed old diagnostics…')

        self.start_diagnostic_task(title,'diagnostic_cleanup_scan',
            lambda:cleanup_candidates(directory),preview,'Checking outdated diagnostics…')

    def export_ocr_evidence(self):
        if not self.diagnostic_export_available():return
        data=getattr(self,'ocr_evidence',None)
        if data is None or not any(data.count()):
            messagebox.showinfo('OCR evidence','Enable collection in Settings → Advanced, start a new session and generate chat messages first.',parent=self.root);return
        with diagnostic_memory('evidence_manual_confirm'):
            confirmed=messagebox.askokcancel('Export OCR evidence','This ZIP contains selected game chat images, OCR results and capture settings. Review its contents before sharing. Export now?',parent=self.root)
        if not confirmed or not self.diagnostic_export_available():return
        if data is not getattr(self,'ocr_evidence',None):
            messagebox.showinfo('OCR evidence','The evidence collection changed. Please review and export again.',parent=self.root);return
        with diagnostic_memory('evidence_export_dialog'):
            path=filedialog.asksaveasfilename(parent=self.root,defaultextension='.zip',filetypes=[('ZIP','*.zip')],initialdir=self.diagnostic_initial_dir(),initialfile='l2-ocr-evidence.zip')
        if not path or not self.diagnostic_export_available():return
        if data is not getattr(self,'ocr_evidence',None):
            messagebox.showinfo('OCR evidence','The evidence collection changed. Please review and export again.',parent=self.root);return
        try:
            from ocr_evidence import OcrEvidence
            with diagnostic_memory('evidence_manual_prepare'):prepared=data.prepare_export(self.ocr_evidence_metadata())
            self.start_manual_diagnostic_export('OCR evidence','evidence_manual_export',OcrEvidence.write_prepared,path,prepared)
        except Exception as e:messagebox.showerror('OCR evidence',str(e),parent=self.root)
    def target_evidence_status_text(self):
        from target_evidence_sampler import target_status_text
        choice=getattr(self,'diagnostics_var',None) or getattr(self,'target_evidence_var',None)
        return target_status_text(getattr(self,'target_evidence_sampler',None),
            getattr(self,'target_evidence_setup',None),
            running=bool(self.running),requested=bool(choice is not None and choice.get()))

    def show_target_evidence_status(self):
        messagebox.showinfo('Target evidence status',self.target_evidence_status_text(),parent=self.root)

    def export_target_evidence(self):
        if not self.diagnostic_export_available():return
        sampler=getattr(self,'target_evidence_sampler',None)
        if sampler is None or not sampler.evidence.count():
            messagebox.showinfo('Target evidence',self.target_evidence_status_text()+'\n\nCalibrate the target frame and keep the game visible and focused during tracking.',parent=self.root);return
        if not messagebox.askokcancel('Target evidence','Export retained target-frame crops and capture timestamps? Images may include player or target names. Review before sharing. No automatic upload.',parent=self.root):return
        if not self.diagnostic_export_available():return
        if sampler is not getattr(self,'target_evidence_sampler',None):
            messagebox.showinfo('Target evidence','The session changed. Export again.',parent=self.root);return
        path=filedialog.asksaveasfilename(parent=self.root,defaultextension='.zip',
            filetypes=[('ZIP','*.zip')],initialdir=self.diagnostic_initial_dir(),initialfile='l2-target-evidence.zip')
        if not path or not self.diagnostic_export_available():return
        if sampler is not getattr(self,'target_evidence_sampler',None):
            messagebox.showinfo('Target evidence','The session changed. Export again.',parent=self.root);return
        try:
            if Path(path).suffix.lower()!='.zip':raise ValueError('Choose a ZIP filename for target evidence.')
            from target_evidence import write_evidence
            prepared=sampler.evidence.snapshot()
            if not prepared['samples']:raise ValueError('No retained target evidence.')
            self.start_manual_diagnostic_export('Target evidence','target_evidence_export',write_evidence,path,prepared)
        except Exception as e:messagebox.showerror('Target evidence',str(e),parent=self.root)

    def evidence_snapshot_controls(self,parent):
        """Shared time window in Advanced settings and OCR Review."""
        if not hasattr(self,'snapshot_window'):
            self.snapshot_window=tk.StringVar(master=self.root,value='5 minutes')
        row=ttk.Frame(parent)
        ttk.Label(row,text='Recent evidence:').pack(side='left',padx=(0,6))
        ttk.Combobox(row,textvariable=self.snapshot_window,values=('5 minutes','15 minutes','30 minutes'),state='readonly',width=12).pack(side='left')
        ttk.Button(row,text='Save evidence snapshot',command=self.export_evidence_snapshot).pack(side='left',padx=(8,0))
        if not hasattr(self,'diagnostic_export_status'):
            self.diagnostic_export_status=tk.StringVar(master=self.root,value='')
        ttk.Label(row,textvariable=self.diagnostic_export_status,style='Muted.TLabel').pack(side='left',padx=(8,0))
        return row

    def export_evidence_snapshot(self):
        from evidence_snapshot import prepare_snapshot,write_snapshot,NoRecentEvidence
        if not self.diagnostic_export_available():return
        minutes=RECENT_MINUTES.get(self.snapshot_window.get(),5)
        with diagnostic_memory('evidence_snapshot_confirm'):
            confirmed=messagebox.askokcancel('Evidence snapshot',
            f'Save retained OCR samples, resource readings, opted-in HP/MP masks and target crops recorded in the last {minutes} minutes to the local diagnostics folder? Chat rows may contain player names. Review before sharing. No upload is performed.',parent=self.root)
        if not confirmed or not self.diagnostic_export_available():return
        try:
            directory=self.manual_bundle_directory()
            if directory is None or not self.diagnostic_export_available():return
            with diagnostic_memory('evidence_snapshot_prepare'):
                data=getattr(self,'ocr_evidence',None)
                metadata=self.ocr_evidence_metadata() if data is not None else {}
                vital=getattr(getattr(self,'player',None),'vital_monitor',None)
                extra={'vital':vital} if vital is not None else {}
                sampler=getattr(self,'target_evidence_sampler',None)
                if sampler is not None:extra['target_evidence']=sampler.evidence
                prepared=prepare_snapshot(minutes,data,getattr(self,'resource_monitor',None),metadata,**extra)
            self.start_diagnostic_export('Evidence snapshot','evidence_snapshot',write_snapshot,directory,prepared,'Full diagnostics and session evidence are unchanged.')
        except NoRecentEvidence as exc:
            messagebox.showinfo('Evidence snapshot',str(exc),parent=self.root)
        except Exception as exc:
            diagnostic('Evidence snapshot preparation failed',exc_info=True)
            messagebox.showerror('Evidence snapshot',str(exc),parent=self.root)

    def archive_task_available(self,title):
        if not self.diagnostic_export_available():return False
        if not getattr(self,'archive',None):
            messagebox.showerror(title,'Session archive is unavailable.',parent=self.root);return False
        if self.running or self.pending or getattr(self,'selecting',False):
            messagebox.showinfo(title,'Stop tracking and finish pending OCR before running this archive operation.',parent=self.root);return False
        if self.archive_backup_lock.locked():
            messagebox.showinfo(title,'A history backup is in progress. Try again when it finishes.',parent=self.root);return False
        return True

    def start_archive_task(self,title,operation,task,complete,status):
        # Prevent new tracking, another archive task, and automatic backup
        # maintenance while SQLite reads/copies the stopped session archive.
        lock=self.archive_backup_lock
        if not lock.acquire(blocking=False):
            messagebox.showinfo(title,'A history backup is in progress. Try again when it finishes.',parent=self.root);return
        def work():
            try:return task()
            finally:lock.release()
        if not self.start_diagnostic_task(title,operation,work,complete,status):
            lock.release()

    def check_session_archive(self):
        title='Archive integrity'
        if not self.archive_task_available(title):return
        archive=self.archive
        def complete(result):
            counts='\n'.join(f"{k.replace('_',' ').title()}: {v}" for k,v in sorted(result['counts'].items()))
            issues='\n'.join(f"{k.replace('_',' ').title()}: {v}" for k,v in sorted(result['issues'].items()))
            self.diagnostic_export_state('Archive check complete.')
            if result['ok']:messagebox.showinfo(title,'No issues found by this check.\n\n'+counts,parent=self.root)
            else:messagebox.showwarning(title,'Potential issues found. No records changed.\n\n'+issues,parent=self.root)
        self.start_archive_task(title,'archive_integrity_check',archive.inspect,complete,'Checking session archive…')

    def export_session_archive(self):
        title='Archive backup'
        if not self.archive_task_available(title):return
        path=filedialog.asksaveasfilename(parent=self.root,defaultextension='.sqlite3',filetypes=[('SQLite archive','*.sqlite3')],initialfile='l2-session-backup.sqlite3')
        if not path:return
        # The native dialog runs a nested event loop. Recheck lifecycle and
        # checkpoint after it closes so the worker includes the latest save.
        if not self.archive_task_available(title) or not self.save_session():return
        archive=self.archive
        def complete(saved):
            self.diagnostic_export_state('Archive backup saved.')
            messagebox.showinfo(title,'Saved a checked copy of your session archive. Review before sharing; it contains saved game data.\n\n'+str(saved),parent=self.root)
        self.start_archive_task(title,'archive_manual_backup',lambda:archive.backup(path),complete,'Saving session archive backup…')

    def managed_backup_directory(self):
        return self.archive.path.parent/'session-backups'

    def open_managed_backups(self):
        try:
            if not self.archive:raise ValueError('Session archive is unavailable.')
            folder=self.managed_backup_directory()
            folder.mkdir(parents=True,exist_ok=True)
            os.startfile(folder)
        except (OSError,ValueError) as e:messagebox.showwarning('History backups',str(e),parent=self.root)

    def schedule_archive_backup(self):
        """Start only while idle; the worker never calls Tk."""
        if not self.archive:return
        interval=300000
        if self.updates.idle() and self.archive_backup_lock.acquire(blocking=False):
            try:
                source=self.archive.path
                directory=self.managed_backup_directory()
                def work():
                    try:
                        with performance.timed('archive_automatic_backup'):
                            saved=daily_backup(source,directory)
                        if saved:diagnostic('Automatic session archive backup completed')
                    except Exception:
                        diagnostic('Automatic session archive backup failed',exc_info=True)
                    finally:self.archive_backup_lock.release()
                threading.Thread(target=work,daemon=True,name='ArchiveBackup').start()
                interval=3600000
            except Exception:
                self.archive_backup_lock.release()
                diagnostic('Could not prepare or start archive backup worker',exc_info=True)
        self.root.after(interval,self.schedule_archive_backup)

    def open_diagnostic_folder(self):
        try:os.startfile(evidence_directory())
        except OSError as e:messagebox.showwarning('Diagnostics',str(e),parent=self.root)

    def open_application_logs(self):
        try:
            folder=settings.settings_path().parent;folder.mkdir(parents=True,exist_ok=True);os.startfile(folder)
        except OSError as e:messagebox.showwarning('Application logs',str(e),parent=self.root)
