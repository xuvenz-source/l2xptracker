"""Startup-only preference snapshots must not become persistent caches."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import preferences as p
import hud_layout
import hud_pair

class StartupPreferenceTests(unittest.TestCase):
    def test_single_read_for_initial_tracker_settings_and_overlay_positions(self):
        data=dict(pause_on_blur=True,auto_update=False,hud_opacity=78,hud_net_adena=True,
                  sidebar_collapsed=True,resource_monitor_opt_in=True,numeric_templates_opt_in=True,
                  update_channel='experimental',backup_retention=1,ocr_evidence_opt_in=True,
                  hud_layout={'enabled':['hp','mp'],'vital_style':'Globes'},
                  loot_hud_position=[40,50],main_hud_position=[60,70],vitals_hud_position=[80,90],
                  hp_globe_position=[100,110],mp_globe_position=[120,130])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'prefs.json'
            path.write_text(json.dumps(data),encoding='utf-8')
            readers=(p.load_focus_pause,p.load_auto_update,p.load_hud_opacity,p.load_hud_net_adena,
                     p.load_numeric_templates,p.load_update_channel,p.load_backup_retention,p.load_ocr_evidence,hud_layout.load)
            expected=[fn(path) for fn in readers]
            with patch('preferences.preference_path',return_value=path),patch.object(Path,'read_text',autospec=True,side_effect=Path.read_text) as reads:
                snap=p.read_preferences()
                actual=[fn(snapshot=snap) for fn in readers]
                self.assertEqual(actual,expected)
                self.assertTrue(p.read_bool('sidebar_collapsed',False,snapshot=snap))
                self.assertTrue(p.read_bool('resource_monitor_opt_in',False,snapshot=snap))
                self.assertEqual(hud_pair.load_loot_position(snapshot=snap),(40,50))
                self.assertEqual(hud_pair.load_main_position(snapshot=snap),(60,70))
                self.assertEqual(hud_pair.load_vitals_position(snapshot=snap),(80,90))
                self.assertEqual(hud_pair.load_position('hp_globe_position',snapshot=snap),(100,110))
                self.assertEqual(hud_pair.load_position('mp_globe_position',snapshot=snap),(120,130))
                self.assertEqual(reads.call_count,1)
                self.assertEqual(snap,data)
            # External changes and normal writes must still take effect on
            # subsequent runtime reads, even if a caller retains a snapshot.
            p.write_preferences({'hud_opacity':55,'auto_update':True},path)
            self.assertEqual(p.load_hud_opacity(path),55)
            self.assertTrue(p.load_auto_update(path))
            self.assertEqual(p.load_hud_opacity(snapshot=snap),78)
            self.assertFalse(p.load_auto_update(snapshot=snap))

    def test_empty_and_malformed_snapshot_use_same_defaults_as_disk(self):
        readers=(p.load_focus_pause,p.load_auto_update,p.load_hud_opacity,p.load_hud_net_adena,
                 p.load_numeric_templates,p.load_update_channel,p.load_backup_retention,p.load_ocr_evidence,hud_layout.load)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'prefs.json'
            for raw in ('invalid','[]','{}',json.dumps(dict(
                pause_on_blur=1,auto_update='false',hud_opacity=999,hud_net_adena=None,
                numeric_templates_opt_in='yes',update_channel=['experimental'],backup_retention=True,
                ocr_evidence_opt_in=2,hud_layout='invalid',loot_hud_position=[-1,0]))):
                path.write_text(raw,encoding='utf-8')
                snap=p.read_preferences(path)
                expected=[fn(path) for fn in readers]
                with patch('preferences.read_preferences',side_effect=AssertionError('snapshot should not read disk')),patch('hud_layout.read_preferences',side_effect=AssertionError('snapshot should not read disk')),patch('hud_pair.read_preferences',side_effect=AssertionError('snapshot should not read disk')):
                    self.assertEqual([fn(snapshot=snap) for fn in readers],expected)
                    self.assertIsNone(hud_pair.load_loot_position(snapshot=snap))
