import unittest
from unittest.mock import patch
import numpy as np
from native_row_preview import ObservedRows
from native_wrap_buffer import NativeWrapBuffer

CTX='background_obstructed'


def row(value):
    return np.full((15,20,3),value,np.uint8)


def batch(seq,values,predecessor=0,*,generation=0,context=CTX,continuity=1,received=None):
    return ObservedRows(seq,generation,seq*.1 if received is None else received,
        context,np.stack([row(x) for x in values]),
        None if predecessor is None else row(predecessor),continuity)


class NativeWrapTests(unittest.TestCase):
    def setUp(self):
        self.buffer=NativeWrapBuffer({'item':'#00FF00'})
        p=patch('native_wrap_buffer.SweepCaptureBuffer.tail',
                side_effect=lambda r,c:{1:'by using',2:'continuation'}.get(int(r[0,0,0])))
        p.start();self.addCleanup(p.stop)

    def values(self,jobs):
        return [(stamp,[int(r[0,0,0]) for r in rows]) for stamp,rows in jobs]

    def hold(self):
        self.assertEqual(self.values(self.buffer.observe('a',.1,batch(1,[9,1]))),[('a',[9])])

    def test_verified_pair_and_remaining_rows_keep_order(self):
        self.hold()
        jobs=self.buffer.observe('b',.2,batch(2,[2,8],1))
        self.assertEqual(self.values(jobs),[('a',[1,2]),('b',[8])])
        self.assertEqual(self.buffer.report()['paired_prefixes'],1)
        self.assertEqual(self.buffer.flush(),[])

    def test_mismatched_predecessor_or_context_releases_separately(self):
        for kwargs in ({'predecessor':9},{'continuity':2},{'generation':1},
                       {'context':'focused'},{'predecessor':None},{'continuity':None}):
            with self.subTest(kwargs=kwargs):
                self.buffer=NativeWrapBuffer({})
                self.hold()
                params={'predecessor':1,**kwargs}
                jobs=self.buffer.observe('b',.2,batch(2,[2],**params))
                self.assertEqual(self.values(jobs),[('a',[1]),('b',[2])])

    def test_timeout_and_source_reset_preserve_prefix_once(self):
        self.hold()
        self.assertEqual(self.buffer.expire(.5),[])
        self.assertEqual(self.values(self.buffer.expire(.9)),[('a',[1])])
        self.assertEqual(self.buffer.flush(),[])
        self.buffer.reset_source()
        self.hold()
        self.assertEqual(self.values(self.buffer.reset_source()),[('a',[1])])
        self.assertEqual(self.values(self.buffer.observe('b',.1,batch(1,[2],1))),[('b',[2])])

    def test_duplicate_does_not_replay_and_expired_batch_is_discarded(self):
        self.hold()
        self.assertEqual(self.values(self.buffer.observe('dup',.15,batch(1,[1]))),[('a',[1])])
        self.assertEqual(self.buffer.observe('old',1.,batch(2,[2],1)),[])
        self.assertEqual(self.buffer.report()['expired_rows'],1)

    def test_single_frame_pair_remains_adjacent(self):
        self.assertEqual(self.values(self.buffer.observe('a',.1,batch(1,[1,2]))),[('a',[1,2])])
        self.assertEqual(self.buffer.flush(),[])

    def test_second_prefix_can_be_held_after_pair(self):
        self.hold()
        self.assertEqual(self.values(self.buffer.observe('b',.2,batch(2,[2,1],1))),[('a',[1,2])])
        self.assertEqual(self.values(self.buffer.flush()),[('b',[1])])


if __name__=='__main__':unittest.main()
