import unittest
from unittest.mock import patch
from history import Archive

class HistoryOverviewTests(unittest.TestCase):
    def test_overview_matches_full_summary(self):
        def original(identifier,events,seconds,complete):
            return dict(id=identifier,name=identifier,kind='original',data=dict(
                start='2026-01-01T00:00:00',end='2026-01-01T01:00:00',
                seconds=seconds,events=events,raw=[],reviews=[] if complete else [{}],
                gaps=0,complete=complete))
        records={
            'a':original('a',[('t','xp','You','XP / SP',100,5,''),
                              ('t','adena','You','Adena',20,None,'')],60,True),
            'b':original('b',[('t','xp','You','XP / SP',None,7,''),
                              ('t','consumable','You','Shot',3,None,'')],120,False),
            'c':original('c',[],0,True),
            'g':dict(id='g',name='Group',kind='merged',data={'sources':['a','b']}),
            'h':dict(id='h',name='Parent',kind='merged',data={'sources':['a','b','a','c'],'children':['g','a','c']}),
        }
        archive=Archive.__new__(Archive)
        originals=archive.original_overviews(records)
        with patch('history.history_counts'),patch('history.cost_report'),patch('history.loot_report'),patch('history.party_report'):
            for identifier in records:
                with self.subTest(identifier=identifier):
                    actual=archive.overview(identifier,records,originals)
                    expected=archive.summary(identifier,records)
                    for key in ('sources','seconds','start','totals','kills','pending','complete'):
                        self.assertEqual(actual[key],expected[key],key)
        parent=archive.overview('h',records,originals)
        self.assertEqual(parent['seconds'],180)
        self.assertEqual(parent['totals']['You','XP / SP'],100)
        self.assertEqual(parent['totals']['You','SP'],12)
        self.assertEqual(parent['kills'],2)
        self.assertEqual(parent['pending'],1)
        self.assertFalse(parent['complete'])

    def test_overview_does_not_build_detailed_reports(self):
        records={'a':dict(id='a',name='A',kind='original',data=dict(
            start='2026-01-01',seconds=0,events=[],reviews=[],complete=True))}
        archive=Archive.__new__(Archive)
        with patch('history.cost_report',side_effect=AssertionError('unexpected detail calculation')):
            self.assertEqual(archive.overview('a',records,archive.original_overviews(records))['seconds'],0)
