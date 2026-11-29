import unittest,tkinter as tk
from unittest.mock import patch
from status_telemetry import ProcessSampler,telemetry_values,working_set
from prestige_art import CardTrim
from appearance import theme_palette

class TelemetryTests(unittest.TestCase):
    def test_cpu_baseline_and_multicore(self):
        s=ProcessSampler()
        self.assertIsNone(s.sample(10,1))
        self.assertAlmostEqual(s.sample(12,4),150)
        self.assertIsNone(s.sample(12,4))
        self.assertAlmostEqual(s.sample(14,5),50)
    def test_unknown_values_never_invented(self):
        self.assertEqual(telemetry_values(None,None,None,None),('CPU —','RAM —','Queue —','OCR —'))
        self.assertEqual(telemetry_values(25,10485760,3,51.5),('CPU 25.0%','RAM 10 MiB','Queue 3','OCR 52 ms'))
        with patch('status_telemetry.os.name','posix'):self.assertIsNone(working_set())
    def test_trim_switching(self):
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No display')
        try:
            root.geometry('320x100')
            trim=CardTrim(root);trim.configure(width=320);trim.pack(fill='x');root.update()
            self.assertGreaterEqual(trim.winfo_width(),8,'Canvas must be laid out before checking decoration')
            trim.draw(theme_palette('prestige','dark'),'prestige');root.update_idletasks()
            self.assertEqual(int(trim.cget('height')),8)
            self.assertGreater(len(trim.find_all()),1)
            trim.draw(theme_palette('classic','light'),'classic');root.update_idletasks()
            self.assertEqual(int(trim.cget('height')),1)
            self.assertEqual(len(trim.find_all()),1)
        finally:root.destroy()
