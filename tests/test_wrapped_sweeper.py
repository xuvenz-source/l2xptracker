"""Offline replay of observed wrapped Sweeper suffix geometry.

Recipient and item OCR are synthetic. No raw character names are retained.
"""
import queue
import unittest
from unittest.mock import Mock,patch
from collections import Counter
import numpy as np
from tracker import App,configured_ocr_rows,parse
from sweeper import wrapped_consensus
from chat_style import CUSTOM_COLOURS
from history import count_kills,totals_for
from loot_values import loot_report
from test_evidence_06331 import TAIL_PAIR,SUFFIX_PAIR,mask_row

PREFIX='Visitor has obtained 3 Antidote(s) by using'
TAIL='sweeper.'
COMPLETE=PREFIX+' '+TAIL

def pair():
    return (mask_row(TAIL_PAIR,12,44,5,266),
            mask_row(SUFFIX_PAIR,10,47,7,24))

class WrappedSweeperTests(unittest.TestCase):
    def test_consensus_needs_three_full_matching_claims(self):
        self.assertEqual(wrapped_consensus([PREFIX]*3,[TAIL]*3),COMPLETE)
        for bad in (PREFIX.replace('3','2'),PREFIX.replace('Visitor','Other'),
                    PREFIX.replace('Antidote','Stem'),PREFIX.replace('by using','by')):
            self.assertIsNone(wrapped_consensus([PREFIX,PREFIX,bad],[TAIL]*3))
        self.assertIsNone(wrapped_consensus([PREFIX]*3,[TAIL,TAIL,'sweep.']))
        self.assertIsNone(wrapped_consensus([PREFIX]*2,[TAIL]*3))

    def test_adjacent_pair_counted_once_and_evidence_preserved(self):
        evidence=Mock()
        with patch('tracker.single_ocr',side_effect=[PREFIX]*3+[TAIL]*3) as ocr:
            result=list(configured_ocr_rows(pair(),CUSTOM_COLOURS,evidence=evidence))
        self.assertEqual(result,[('line',COMPLETE)])
        self.assertEqual(ocr.call_count,6)
        evidence.record.assert_called_once()
        args=evidence.record.call_args.args
        self.assertEqual(args[0].shape,(34,345,3))
        self.assertEqual(len(args[2]),6)
        self.assertEqual(evidence.record.call_args.kwargs['accepted_item'],('Visitor','Antidote',3))
        self.assertTrue(evidence.record.call_args.kwargs['sweeper'])
        self.assertEqual(evidence.record.call_args.kwargs['row_count'],2)
        events=[('t',*parse(result[0][1]),result[0][1])]
        self.assertEqual(totals_for(events)[('Visitor','Antidote')],3)
        self.assertEqual(count_kills(events),0)

    def test_failed_ocr_pass_preserves_pair_and_later_rewards(self):
        with patch('tracker.single_ocr',side_effect=[RuntimeError('timeout'),PREFIX,PREFIX,TAIL,TAIL,TAIL]+[PREFIX]*3+[TAIL]*3):
            result=list(configured_ocr_rows(pair()+pair(),CUSTOM_COLOURS))
        self.assertEqual([k for k,_ in result],['uncertain:item','line'])
        self.assertEqual(result[1][1],COMPLETE)

    def test_repeated_adjacent_pairs_are_distinct_rewards(self):
        rows=pair()+pair()
        with patch('tracker.single_ocr',side_effect=([PREFIX]*3+[TAIL]*3)*2):
            result=list(configured_ocr_rows(rows,CUSTOM_COLOURS))
        self.assertEqual(result,[('line',COMPLETE),('line',COMPLETE)])

    def test_conflicting_pair_creates_one_review_not_reward(self):
        with patch('tracker.single_ocr',side_effect=[PREFIX,PREFIX,PREFIX.replace('3','2')]+[TAIL]*3):
            result=list(configured_ocr_rows(pair(),CUSTOM_COLOURS))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0][0],'uncertain:item')
        self.assertIn('native Sweeper suffix: adjacent verified rows',result[0][1])

    def test_unrelated_physical_row_prevents_join(self):
        a,b=pair()
        with patch('tracker.single_ocr',side_effect=[PREFIX]*3+[TAIL]*3):
            result=list(configured_ocr_rows([a,np.zeros_like(a),b],CUSTOM_COLOURS))
        self.assertEqual([k for k,_ in result],['uncertain:item','uncertain:item'])

    def test_same_timestamp_separate_capture_jobs_never_join(self):
        a,b=pair()
        app=App.__new__(App);app.inbox=queue.Queue();app.session_colours=CUSTOM_COLOURS
        app.session_templates=False
        jobs=queue.Queue()
        for row in (a,b):jobs.put(('t',np.array([row])))
        jobs.put(None)
        with patch('tracker.single_ocr',side_effect=[PREFIX]*3+[TAIL]*3):
            app._worker_loop(jobs)
        result=[app.inbox.get_nowait(),app.inbox.get_nowait()]
        self.assertTrue(app.inbox.empty())
        self.assertEqual([k for k,_ in result],['uncertain:item','uncertain:item'])

    def test_reduced_reward_values_remain_actual_observations(self):
        # User reports halved XP and Adena; SP behavior is not established.
        lines=['You have acquired 156 XP and 6 SP.','You have earned 100 Adena.',
               'You have acquired 78 XP and 6 SP.','You have earned 50 Adena.']
        events=[('t',*parse(line),line) for line in lines]
        totals=totals_for(events)
        self.assertEqual(totals['You','XP / SP'],234)
        self.assertEqual(totals['You','Adena'],150)
        self.assertEqual(totals['You','SP'],12)
        self.assertEqual(count_kills(events),2)
