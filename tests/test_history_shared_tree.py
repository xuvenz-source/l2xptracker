"""Shared archive branches must preserve every visible path and original."""
import unittest
from unittest.mock import patch
from history import Archive,history_children,history_forest

def fixture():
    def original(i):
        return dict(id=i,name=i,kind='original',data={})
    def group(i,sources,children):
        return dict(id=i,name=i,kind='merged',data=dict(sources=sources,children=children))
    records={i:original(i) for i in ('a','b','c')}
    records['shared']=group('shared',['a','b'],['a','b'])
    records['first']=group('first',['a','b','c'],['shared','c'])
    records['second']=group('second',['a','b'],['shared'])
    records['third']=group('third',['a','b'],['shared','a'])
    summaries={i:dict(start='2026-01-01') for i in records}
    return records,summaries

class SharedTreeTests(unittest.TestCase):
    def test_shared_source_validation_once_per_unique_child(self):
        records,_=fixture()
        with patch.object(Archive,'sources',wraps=Archive.sources) as read:
            children=history_children(records)
        self.assertEqual(children,{'shared':['a','b'],'first':['shared','c'],
                                   'second':['shared'],'third':['shared','a']})
        self.assertEqual([c.args[0][0] for c in read.call_args_list],['a','b','shared','c'])

    def test_shared_group_retains_every_path_and_order(self):
        records,summaries=fixture()
        paths=list(history_forest(records,summaries))
        self.assertEqual(paths,[
            ('third',),('third','shared'),('third','shared','b'),('third','shared','a'),('third','a'),
            ('second',),('second','shared'),('second','shared','b'),('second','shared','a'),
            ('first',),('first','shared'),('first','shared','b'),('first','shared','a'),('first','c')])
        self.assertEqual(len(paths),len(set(paths)))

    def test_cycle_is_path_local_and_corrupt_source_still_rejected(self):
        records,summaries=fixture()
        records['shared']['data']['children'].append('second')
        paths=list(history_forest(records,summaries))
        self.assertTrue(all(len(path)==len(set(path)) for path in paths))
        self.assertIn(('third','shared','second'),paths)
        self.assertIn(('first','shared','second'),paths)
        records['shared']['data']['sources'].append('missing')
        with self.assertRaisesRegex(ValueError,'missing'):
            list(history_forest(records,summaries))
