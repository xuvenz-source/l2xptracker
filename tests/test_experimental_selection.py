import tempfile
import unittest
import numpy as np
from experimental_selection import score, select_profiles, save_selected_profiles
from pathlib import Path
import json


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.masks = {str(i):np.ones((2,i+1),dtype=bool) for i in range(10)}
        self.reference = {d:[self.masks[d].copy()] for d in '01234'}

    def test_exact(self):
        self.assertEqual(score(self.masks,self.reference),5)

    def test_insufficient_reference(self):
        self.assertIsNone(score(self.masks,{'0':self.reference['0']}))

    def test_mismatch(self):
        self.reference['4']=[np.zeros((2,5),dtype=bool)]
        self.assertIsNone(score(self.masks,self.reference))

    def test_collision(self):
        self.masks['9']=self.masks['8']
        self.assertIsNone(score(self.masks,self.reference))

    def test_missing_font(self):
        with tempfile.TemporaryDirectory() as directory:
            config,counts=select_profiles(directory)
        self.assertEqual(config,{'schema':1,'profiles':[]})
        self.assertEqual(len(counts),6)
        self.assertTrue(all(v==0 for v in counts.values()))


class SaveTests(unittest.TestCase):
    def test_save_and_preserve(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'profiles.json'
            config={'schema':1,'profiles':[{'kind':'xp'}]}
            self.assertTrue(save_selected_profiles(path,config))
            self.assertEqual(json.loads(path.read_text()),config)
            with self.assertRaises(FileExistsError):
                save_selected_profiles(path,{'schema':1,'profiles':[{'kind':'adena'}]})
            self.assertEqual(json.loads(path.read_text()),config)
            self.assertEqual(list(path.parent.iterdir()),[path])

    def test_empty_not_saved(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'profiles.json'
            self.assertFalse(save_selected_profiles(path,{'schema':1,'profiles':[]}))
            self.assertFalse(path.exists())


if __name__=='__main__':
    unittest.main()
