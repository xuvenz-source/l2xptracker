"""Character folders and bounded passive name confirmation regression tests."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
import numpy as np
from history import Archive
from character_identity import CharacterMonitor,clean_character,name_region_inside,read_character
from leveling import clean_status


def payload(name=None,changed=False):
    return dict(start='2026-12-06T12:00:00',end='2026-12-06T12:01:00',seconds=60,
                events=[],raw=[],gaps=0,reviews=[],next_review=1,complete=True,
                character=name,character_changed=changed)


class CharacterArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.archive=Archive(Path(self.temp.name)/'sessions.sqlite3')

    def test_late_confirmation_and_case_insensitive_folder_reuse(self):
        a=self.archive
        a.save('a','Session A',payload())
        self.assertNotIn('folder',a.organised_records()['a'])
        a.save('a','Session A',payload('AdenKnight'))
        a.save('b','Session B',payload('adenknight'))
        records=a.organised_records()
        folder=records['a']['folder']
        self.assertEqual(records['b']['folder'],folder)
        self.assertEqual(records[folder]['name'],'AdenKnight')
        self.assertEqual(a.overview()[1]['a']['characters'],['AdenKnight'])
        a.rename('a','My farm')
        a.save('a','Session A',payload('AdenKnight'))
        self.assertEqual(a.record('a')['name'],'My farm')

    def test_explicit_destination_and_manual_root_are_never_overwritten(self):
        a=self.archive
        folder=a.create_folder('My destination')
        a.set_default_folder(folder)
        a.save('a','Session A',payload())
        a.save('a','Session A',payload('AdenKnight'))
        self.assertEqual(a.organised_records()['a']['folder'],folder)
        a.set_default_folder('')
        a.save('b','Session B',payload())
        a.move_entries(['b'],'')
        a.save('b','Session B',payload('AdenKnight'))
        self.assertEqual(a.organised_records()['b']['folder'],'')

    def test_changed_character_and_legacy_records_remain_safe(self):
        a=self.archive
        old=payload();old.pop('character');old.pop('character_changed')
        a.save('old','Legacy',old)
        a.save('a','Session A',payload('AdenKnight',True))
        self.assertNotIn('folder',a.organised_records()['a'])
        self.assertEqual(a.overview()[1]['old']['characters'],[])
        self.assertTrue(a.overview()[1]['a']['character_changed'])
        a.save('b','Session B',payload('AdenKnight'))
        folder=a.organised_records()['b']['folder']
        a.save('b','Session B',payload('AdenKnight',True))
        self.assertEqual(a.organised_records()['b']['folder'],folder)

    def test_explicit_root_and_automatic_modes_are_distinct_and_legacy_compatible(self):
        from history import AUTO_CHARACTER_DESTINATION
        a=self.archive
        self.assertTrue(a.automatic_character_folders())
        a.set_default_folder('')
        self.assertFalse(a.automatic_character_folders())
        a.save('root','Root session',payload())
        a.set_default_folder(AUTO_CHARACTER_DESTINATION)
        self.assertTrue(a.automatic_character_folders())
        a.save('root','Root session',payload('AdenKnight'))
        self.assertEqual(a.organised_records()['root']['folder'],'')
        a.save('auto','Auto session',payload('AdenKnight'))
        self.assertTrue(a.organised_records()['auto']['folder'])
        with a.db() as db:
            self.assertIsNone(db.execute("SELECT value FROM history_preferences WHERE key='destination'").fetchone())

    def test_ambiguous_sections_do_not_route(self):
        a=self.archive
        a.create_folder('AdenKnight');a.create_folder('adenknight')
        a.save('a','Session A',payload('AdenKnight'))
        self.assertNotIn('folder',a.organised_records()['a'])

    def test_search_matches_saved_character_even_if_manually_moved(self):
        from history_ui import filtered_history_paths
        a=self.archive
        a.save('a','Session A',payload('AdenKnight'))
        a.move_entries(['a'],'')
        records,summaries=a.overview()
        self.assertEqual(filtered_history_paths([['a']],records,summaries,'adenknight'),[['a']])


class ImmediateThread:
    def __init__(self,target,daemon):self.target=target
    def start(self):self.target()


class CharacterMonitorTests(unittest.TestCase):
    def setup_monitor(self,reader):
        frame=dict(left=10,top=20,width=100,height=50)
        region=dict(left=30,top=22,width=50,height=10)
        config=dict(vitals=dict(frame=frame),name_region=region)
        app=SimpleNamespace(running=True,session_id='a',session_character=None,session_character_changed=False)
        rgb=np.zeros((50,100,3),np.uint8)
        return CharacterMonitor(reader),app,config,rgb

    def test_two_captures_then_reuse_and_warn_on_character_change(self):
        reader=Mock(side_effect=['AdenKnight','AdenKnight','OtherChar','OtherChar'])
        m,a,c,rgb=self.setup_monitor(reader)
        def step(t):m.observe_frame(a,c,(1,0,1),t,rgb,t)
        with patch('character_identity.threading.Thread',ImmediateThread):
            step(0);step(1)
            self.assertIsNone(a.session_character)
            step(2);step(3)
            self.assertEqual(a.session_character,'AdenKnight')
            self.assertEqual(reader.call_count,2)
            step(13);self.assertEqual(reader.call_count,2)
            rgb[3,21]=255
            step(14);step(15);step(16);step(17)
            self.assertEqual(a.session_character,'AdenKnight')
            self.assertTrue(a.session_character_changed)
            self.assertEqual(reader.call_count,4)

    def test_old_worker_cannot_assign_next_session(self):
        reader=Mock(return_value='AdenKnight')
        m,a,c,rgb=self.setup_monitor(reader)
        with patch('character_identity.threading.Thread',ImmediateThread):
            m.observe_frame(a,c,(1,0,1),0,rgb,0)
            a.session_id='b'
            m.observe_frame(a,c,(1,0,2),1,rgb,1)
            self.assertIsNone(a.session_character)
            m.observe_frame(a,c,(1,0,2),2,rgb,2)
            self.assertIsNone(a.session_character)

    def test_invalid_region_and_stale_frame_never_launch_reader(self):
        reader=Mock(return_value='AdenKnight')
        m,a,c,rgb=self.setup_monitor(reader)
        with patch('character_identity.threading.Thread',ImmediateThread):
            m.observe_frame(a,c,(1,0,1),0,rgb,5)
            c['name_region']['left']=0
            m.observe_frame(a,c,(1,0,1),6,rgb,6)
        reader.assert_not_called()

    def test_name_crop_and_clean_text_are_conservative(self):
        self.assertEqual(clean_character(' AdenKnight\n'),'AdenKnight')
        for value in ('HP','You','12345','Aden Knight','Knight!','',None):
            self.assertIsNone(clean_character(value))
        m,a,c,rgb=self.setup_monitor(Mock())
        self.assertTrue(name_region_inside(c['name_region'],c['vitals']['frame']))
        self.assertFalse(name_region_inside(dict(c['name_region'],height=50),c['vitals']['frame']))

    def test_two_ocr_votes_must_agree(self):
        rgb=np.zeros((10,50,3),np.uint8)
        rgb[2:8,10:15]=255
        with patch('pytesseract.image_to_string',side_effect=['AdenKnight\n','AdenKnight']) as ocr:
            self.assertEqual(read_character(rgb),'AdenKnight')
            self.assertEqual(ocr.call_count,2)
        with patch('pytesseract.image_to_string',side_effect=['AdenKnight','AdenKn1ght']):
            self.assertIsNone(read_character(rgb))
        rgb[0,10]=255
        with patch('pytesseract.image_to_string') as ocr:
            self.assertIsNone(read_character(rgb));ocr.assert_not_called()


    def test_status_calibration_preserves_name_only_for_valid_frame(self):
        frame=dict(left=10,top=20,width=100,height=60)
        name=dict(left=30,top=22,width=50,height=10)
        bars={'hp':dict(left=5,top=30,width=90,height=8),
              'mp':dict(left=5,top=42,width=90,height=8)}
        raw=dict(binding=['game','class',300,200],vitals=dict(frame=frame,bars=bars),name_region=name)
        self.assertEqual(clean_status(raw)['name_region'],name)
        self.assertNotIn('name_region',clean_status(dict(raw,name_region=dict(name,left=0))))
        self.assertNotIn('name_region',clean_status(dict(raw,vitals=None)))


    def test_interruption_discards_pending_vote_and_inflight_result(self):
        reader=Mock(return_value='AdenKnight')
        m,a,c,rgb=self.setup_monitor(reader)
        def step(t):m.observe_frame(a,c,(1,0,1),t,rgb,t)
        with patch('character_identity.threading.Thread',ImmediateThread):
            step(0);step(1)
            self.assertIsNotNone(m.pending)
            m.invalidate()
            self.assertIsNone(m.pending)
            step(2) # first vote after interruption
            m.invalidate() # result is queued but not delivered
            step(3) # old queued result is ignored
            step(4) # new first vote
            self.assertIsNone(a.session_character)
            step(5);step(6)
            self.assertEqual(a.session_character,'AdenKnight')
            self.assertEqual(reader.call_count,4)

    def test_vital_monitor_invalidates_character_on_lost_frame_and_policy_change(self):
        from vital_monitor import VitalMonitor
        from session_pause import PauseGate
        from leveling import binding_for
        from test_v06 import TARGET
        m=VitalMonitor();m.character_invalidator=Mock()
        a=SimpleNamespace(target=TARGET,running=True,selecting=False,run_id=1,pause_gate=PauseGate())
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid)
        m.key=key;m.capture_busy=True
        with patch('vital_monitor.threading.Thread'):
            m.frames.put((key,10,None))
            m.tick(a,config,1,10)
            m.character_invalidator.assert_called_once()
            a.pause_gate.set_focus_policy(True)
            m.tick(a,config,1,10.25)
            self.assertEqual(m.character_invalidator.call_count,2)


    def test_name_reader_skips_only_irrecoverable_ocr_attempts(self):
        rgb=np.zeros((10,50,3),np.uint8)
        rgb[2:8,10:15]=170
        with patch('pytesseract.image_to_string') as ocr:
            self.assertIsNone(read_character(rgb))
            ocr.assert_not_called() # high threshold has no foreground
        rgb[2:8,10:15]=255
        with patch('pytesseract.image_to_string',return_value='') as ocr:
            self.assertIsNone(read_character(rgb))
            ocr.assert_called_once() # no second vote can repair the first
        with patch('pytesseract.image_to_string',return_value='AdenKnight') as ocr:
            self.assertEqual(read_character(rgb),'AdenKnight')
            self.assertEqual(ocr.call_count,2)

    def test_calibration_name_preview_is_crop_only_and_never_attributes_session(self):
        import queue
        from PIL import Image
        from player_ui import PlayerStatus
        p=PlayerStatus.__new__(PlayerStatus)
        region=dict(left=12,top=5,width=30,height=10)
        p.config=dict(binding=['game','class',100,50],regions={},name_region=region)
        p.calibration_results=queue.Queue()
        p.regions=Mock()
        p.app=SimpleNamespace(session_character=None)
        shot=Image.new('RGB',(100,50))
        shot.putpixel((13,6),(255,255,255))
        with patch('player_ui.threading.Thread',ImmediateThread),patch('player_ui.read_character',return_value='AdenKnight') as read:
            p.preview_regions(shot)
        read.assert_called_once()
        crop=read.call_args.args[0]
        self.assertEqual(crop.shape,(10,30,3))
        self.assertEqual(tuple(crop[1,1]),(255,255,255))
        self.assertEqual(p.calibration_results.get_nowait(),(p.config['binding'],'name',region,'AdenKnight'))
        self.assertIsNone(p.app.session_character)
        p.calibration_preview['name']='AdenKnight (preview only)'
        p.region_labels()
        self.assertIn('name: AdenKnight (preview only)',p.regions.set.call_args.args[0])
