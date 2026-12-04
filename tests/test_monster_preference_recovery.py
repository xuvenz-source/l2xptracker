"""Malformed local monster preferences must not prevent tracker startup."""
import json,tempfile,unittest
from pathlib import Path
from monster_library import load,empty,profile

class MonsterPreferenceRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'preferences.json'
        self.profile=profile(dict(monster='Pincher',rows=[],selected=[],rate=''),16,471,19)
        self.key=self.profile['id']

    def read(self,raw):
        self.path.write_text(json.dumps(dict(monster_library=raw)),encoding='utf-8')
        before=self.path.read_bytes()
        result=load(self.path)
        self.assertEqual(self.path.read_bytes(),before)
        return result

    def test_wrong_container_types_are_ignored_without_rewriting_preferences(self):
        for value in (None,False,1,'bad',{}):
            with self.subTest(value=value):
                raw=dict(profiles=[],active=value,learned=value,party_learned=value)
                self.assertEqual(self.read(raw),empty())

    def test_valid_profiles_and_signatures_survive_mixed_bad_entries(self):
        key=self.key
        solo=dict(id=key,level=20,xp=320,sp=12)
        party=dict(solo,party=['Alice'])
        raw=dict(profiles={key:self.profile,'invalid':None,'wrong':[]},
                 active=[None,{},[],key,key,'unknown'],default=key,full_solo=True,
                 learned=[None,dict(solo,id=[]),solo],party_matching=True,
                 party_learned=[dict(party,id={}),party,party])
        result=self.read(raw)
        self.assertEqual(result['profiles'],{key:self.profile})
        self.assertEqual(result['active'],[key])
        self.assertEqual(result['default'],key)
        self.assertEqual(result['learned'],[solo])
        self.assertEqual(result['party_learned'],[dict(party,party=['alice'])])
        self.assertTrue(result['full_solo'])
        self.assertTrue(result['party_matching'])

    def test_corrupt_active_and_signature_lists_do_not_drop_good_profiles(self):
        for value in (None,True,{},'bad'):
            raw=dict(profiles={self.key:self.profile},active=value,learned=value,party_learned=value)
            result=self.read(raw)
            self.assertEqual(result['profiles'],{self.key:self.profile})
            self.assertEqual(result['active'],[])
            self.assertEqual(result['learned'],[])
            self.assertEqual(result['party_learned'],[])
