import unittest
import tkinter as tk
from unittest.mock import patch
from appearance import Appearance,Dashboard,RateTrend,ProgressRing,trend_values

class PrestigeTests(unittest.TestCase):
    def test_rate_series(self):
        self.assertEqual(trend_values(1800,5000,1000,90),(10000,2000,180))
        self.assertEqual(trend_values(0,1,1,1),(0,0,0))
    def test_dashboard_and_charts(self):
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No display')
        try:
            root.withdraw()
            with patch('appearance.load_mode',return_value='dark'):a=Appearance(root)
            cards=Dashboard(root,with_eta=True);cards.pack()
            trend=RateTrend(root,a);trend.pack()
            ring=ProgressRing(root,a);ring.pack()
            cards.update_metrics(1800,1000,5000,90,100,1,'1h 08m','115')
            self.assertEqual(cards.values[3].get(),'1h 08m')
            self.assertEqual(cards.values[0].get(),'1,800')
            self.assertEqual(cards.labels[0].get(),'NET ADENA / HR*')
            trend.sample('a',1,1,True,2,3);trend.sample('a',31,100,True,200,5)
            self.assertEqual(len(trend.points),2)
            for i in range(3):trend.select(i);self.assertEqual(trend.series,i)
            trend.sample('b',0,0,False);self.assertEqual(trend.points,[])
            ring.update_metrics('19','58.4%','2,500','1h 08m')
            for mode in ('light','dark'):a.apply(mode);root.update_idletasks()
            self.assertEqual(ring.data,('19','58.4%','2,500','1h 08m'))
        finally:root.destroy()

    def test_display_updates_do_not_trigger_unchanged_tcl_variable_traces(self):
        from player_ui import set_changed
        from prestige_dashboard import set_text
        root=tk.Tcl()
        for setter,variable,old,new in (
            (set_changed,tk.StringVar(master=root,value='Idle'),'Idle','Active'),
            (set_changed,tk.DoubleVar(master=root,value=42.0),42.0,43.5),
            (set_text,tk.StringVar(master=root,value='0'),'0','1'),
        ):
            with self.subTest(old=old,new=new):
                changes=[]
                token=variable.trace_add('write',lambda *_:changes.append(variable.get()))
                try:
                    for _ in range(20):setter(variable,old)
                    self.assertEqual(changes,[])
                    setter(variable,new)
                    setter(variable,new)
                    self.assertEqual(changes,[new])
                    # Direct UI edits still invalidate the comparison.
                    variable.set(old)
                    setter(variable,new)
                    self.assertEqual(changes,[new,old,new])
                finally:variable.trace_remove('write',token)
