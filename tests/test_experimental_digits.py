import unittest
import numpy as np
from experimental_digits import ExperimentalDigits, read_consensus


def templates():
    return {str(i): np.ones((2, i+1), dtype=bool) for i in range(10)}


def word(text):
    masks = templates()
    return np.pad(np.concatenate([part for i,d in enumerate(text)
        for part in ([np.zeros((2,1), dtype=bool), masks[d]] if i else [masks[d]])], axis=1), 1)


class ExperimentalDigitsTests(unittest.TestCase):
    def setUp(self):
        self.reader = ExperimentalDigits(templates())

    def test_exact_numbers(self):
        self.assertEqual(self.reader.read(word('123')), 123)
        self.assertEqual(self.reader.read(word('0')), 0)

    def test_invalid_library(self):
        data = templates()
        del data['9']
        with self.assertRaises(ValueError):
            ExperimentalDigits(data)
        data = templates()
        data['9'] = data['8']
        with self.assertRaises(ValueError):
            ExperimentalDigits(data)

    def test_rejections(self):
        self.assertIsNone(self.reader.read(word('01')))
        self.assertIsNone(self.reader.read(word('12345678')))
        self.assertIsNone(self.reader.read(word('12')[1:]))
        a = word('2')
        a[1,1] = False
        self.assertIsNone(self.reader.read(a))

    def test_consensus(self):
        self.assertEqual(read_consensus(self.reader,self.reader,word('12'),word('12')),12)
        self.assertIsNone(read_consensus(self.reader,self.reader,word('12'),word('13')))
        self.assertIsNone(read_consensus(self.reader,self.reader,word('12'),word('01')))


if __name__ == '__main__':
    unittest.main()
