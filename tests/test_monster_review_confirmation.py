"""Modal kill review confirmation must not apply stale session data."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from monster_ui import KillReviewWindow

class MonsterReviewConfirmationTests(unittest.TestCase):
    def review(self):
        w=KillReviewWindow.__new__(KillReviewWindow)
        w.session='session'
        p=dict(id='pincher',drop=dict(monster='Pincher Lv.16'))
        a=w.app=SimpleNamespace(session_id='session',events=[('t','xp','You','XP / SP',320,12,'text')],
            monster_kills={'0':dict(id=None,context=dict(level=20,solo=True,normal=True))},
            monster_library=dict(profiles={'pincher':p},default='pincher',active=['pincher'],learned=[],full_solo=False),
            update_busy=False,reset_request=None,monster_counts_cache=None,update_drop_targets=Mock(),
            save_session=Mock(return_value=True))
        a.set_monster_library=Mock(side_effect=lambda lib:setattr(a,'monster_library',lib))
        w.profiles=[p];w.win=Mock();w.tree=Mock();w.tree.selection.return_value=('0',)
        w.choice=Mock();w.choice.current.return_value=0;w.learn=Mock();w.learn.get.return_value=True
        w.status=Mock();w.refresh=Mock()
        return w,a

    def test_default_confirmation_rejects_session_change_and_changed_reward(self):
        for mode in ('session','event','default','reset'):
            with self.subTest(mode=mode):
                w,a=self.review()
                def confirm(*args,**kwargs):
                    if mode=='session':a.session_id='replacement'
                    elif mode=='event':a.events[0]=('t','xp','You','XP / SP',330,12,'text')
                    elif mode=='default':a.monster_library['default']=None
                    else:a.reset_request=object()
                    return True
                with patch('monster_ui.messagebox.askyesno',side_effect=confirm):w.apply_default()
                self.assertIsNone(a.monster_kills['0']['id'])
                a.save_session.assert_not_called()

    def test_learning_preserves_new_kills_and_unrelated_preference_changes(self):
        w,a=self.review()
        def confirm(*args,**kwargs):
            a.events.append(('u','xp','You','XP / SP',500,20,'new'))
            a.monster_kills['1']=dict(id='other',method='exact')
            a.monster_library['party_matching']=True
            return True
        with patch('monster_ui.messagebox.askyesno',side_effect=confirm):w.apply()
        self.assertEqual(a.monster_kills['0']['id'],'pincher')
        self.assertEqual(a.monster_kills['1'],dict(id='other',method='exact'))
        self.assertTrue(a.monster_library['party_matching'])
        self.assertTrue(a.monster_library['full_solo'])
        self.assertEqual(a.monster_library['learned'],[dict(id='pincher',level=20,xp=320,sp=12)])
        a.save_session.assert_called_once()

    def test_learning_rejects_changed_assignment_or_profile_after_confirmation(self):
        for mode in ('assignment','profile','session'):
            with self.subTest(mode=mode):
                w,a=self.review()
                def confirm(*args,**kwargs):
                    if mode=='assignment':a.monster_kills['0']['id']='other'
                    elif mode=='profile':a.monster_library['profiles']['pincher']['drop']['monster']='Changed'
                    else:a.session_id='replacement'
                    return True
                with patch('monster_ui.messagebox.askyesno',side_effect=confirm):w.apply()
                a.set_monster_library.assert_not_called()
                a.save_session.assert_not_called()

    def test_matching_ignores_stale_rows_and_session(self):
        w,a=self.review();w.tree.get_children.return_value=('0','99')
        w.matching()
        w.tree.selection_set.assert_called_once_with(['0'])
        a.session_id='replacement';w.tree.selection_set.reset_mock()
        w.matching();w.tree.selection_set.assert_not_called()
