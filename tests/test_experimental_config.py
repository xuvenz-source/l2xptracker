import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from experimental_config import load_profiles


class ExperimentalConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)/'profiles.json'
        self.profile = dict(kind='xp',size='Large',font='tahoma.ttf',
                            sha256='a'*64,pixels=12,thresholds=[140,175])

    def write(self, profiles):
        self.path.write_text(json.dumps(dict(schema=1,profiles=profiles)),encoding='utf-8')

    def test_missing(self):
        self.assertEqual(load_profiles(self.path,self.path.parent),({},[]))

    def test_malformed(self):
        self.path.write_text('{',encoding='utf-8')
        readers,errors=load_profiles(self.path,self.path.parent)
        self.assertFalse(readers)
        self.assertTrue(errors)

    @patch('experimental_config.load_readers',return_value=('a','b'))
    def test_valid_and_invalid(self, loader):
        self.write([self.profile,dict(self.profile,kind='adena',font='../tahoma.ttf')])
        readers,errors=load_profiles(self.path,self.path.parent)
        self.assertEqual(readers,{('xp','Large'):('a','b')})
        self.assertEqual(len(errors),1)
        loader.assert_called_once()

    @patch('experimental_config.load_readers',return_value=('a','b'))
    def test_duplicate(self, loader):
        self.write([self.profile,self.profile])
        readers,errors=load_profiles(self.path,self.path.parent)
        self.assertFalse(readers)
        self.assertTrue(errors)

    @patch('experimental_config.load_readers',side_effect=ValueError('bad font'))
    def test_factory_failure(self, loader):
        self.write([self.profile])
        readers,errors=load_profiles(self.path,self.path.parent)
        self.assertFalse(readers)
        self.assertTrue(errors)

    def test_duplicate_json_keys(self):
        self.path.write_text('{"schema":1,"schema":1,"profiles":[]}',encoding='utf-8')
        readers,errors=load_profiles(self.path,self.path.parent)
        self.assertFalse(readers)
        self.assertIn('Duplicate configuration key',errors[0])

    def test_nonstandard_json_constant(self):
        self.path.write_text('{"schema":1,"profiles":[],"extra":NaN}',encoding='utf-8')
        readers,errors=load_profiles(self.path,self.path.parent)
        self.assertFalse(readers)
        self.assertIn('Invalid JSON constant',errors[0])


if __name__=='__main__':
    unittest.main()
