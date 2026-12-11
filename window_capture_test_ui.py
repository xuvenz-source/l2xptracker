"""Experimental source-checkout capture trial panel. No automatic capture."""
import tkinter as tk
from tkinter import ttk,messagebox
from workspace_widgets import wrapped_label
from window_capture_test import TrialController,dependency_available,eligible


class CaptureTestPanel(ttk.LabelFrame):
    def __init__(self,parent,app):
        super().__init__(parent,text='Background window capture — research',padding=8)
        self.app=app;self.controller=TrialController();self.displayed_result=None
        wrapped_label(self,text='Test the bound chat region while the game is covered. This 20-second test does not track rewards, change capture settings or save screenshots. Stop tracking before testing.',limit=590).pack(fill='x',pady=(0,6))
        self.available=dependency_available()
        actions=ttk.Frame(self);actions.pack(fill='x')
        self.start_button=ttk.Button(actions,text='Test window capture',command=self.start)
        self.start_button.pack(side='left')
        self.stop_button=ttk.Button(actions,text='Cancel test',command=self.cancel,state='disabled')
        self.stop_button.pack(side='left',padx=6)
        self.status=tk.StringVar(master=self,value=(
            'Ready — bind the game and chat first.' if self.available else
            'Native test component not installed. Desktop tracking is unchanged.'))
        wrapped_label(self,textvariable=self.status,limit=590).pack(fill='x',pady=(6,2))
        if not self.available:self.start_button.state(['disabled'])

    @property
    def busy(self):return self.controller.busy

    def start(self):
        a=self.app
        if self.busy or not self.available or self.controller.failed_stop:return
        if not eligible(a):
            self.status.set('Stop tracking and finish pending operations before testing.');return
        target=getattr(a,'target',None);region=getattr(a,'region',None);api=getattr(a,'api',None)
        if target is None or not region or api is None:
            self.status.set('Bind the game and chat region first.');return
        region=dict(region)
        if not messagebox.askokcancel('Background capture test',
                'Test only the bound game chat for 20 seconds? Switch to the game briefly, then cover it with another window without minimising. No rewards or screenshots will be saved.',parent=a.root):return
        if not eligible(a) or a.target!=target or a.region!=region:return
        try:self.controller.start(api,target,region)
        except Exception:
            self.status.set('Could not start the capture test. Desktop tracking is unchanged.');return
        self.displayed_result=None
        self.start_button.state(['disabled']);self.stop_button.state(['!disabled'])
        self.status.set('Starting capture — switch to Lineage 2, then cover it with another window.')

    def cancel(self):
        if self.busy:
            self.controller.cancel();self.stop_button.state(['disabled'])
            self.status.set('Stopping capture test…')

    @staticmethod
    def counts_text(counts):
        return (f"Focused: {counts.get('focused_fresh',0):,} frames · "
                f"Background: {counts.get('background_fresh',0):,} frames · "
                f"Changed background chat: {counts.get('background_changed',0):,}")

    def poll(self):
        progress,result=self.controller.poll()
        if progress is not None and self.busy and not self.controller.halt.is_set():
            counts,remaining=progress
            self.status.set(f'{remaining:.0f}s remaining — '+self.counts_text(counts))
        if result is None or result is self.displayed_result:return
        self.displayed_result=result
        self.stop_button.state(['disabled'])
        if not self.controller.failed_stop:self.start_button.state(['!disabled'])
        error=result.get('error')
        if error=='stop_failed':
            text='Native capture did not stop cleanly. Restart the tracker before testing again.'
        elif error:
            text='Capture test unavailable or interrupted. Desktop tracking remains unchanged.'
        elif result.get('cancelled'):
            text='Test cancelled.'
        elif result['counts'].get('background_changed'):
            text='Changing background chat observed; pixel accuracy and reward tracking are not yet verified.'
        elif result['counts'].get('background_fresh'):
            text='Background frames observed, but no changing chat was sampled.'
        else:text='No background frames observed. This test is inconclusive.'
        self.status.set(text+' '+self.counts_text(result['counts']))
