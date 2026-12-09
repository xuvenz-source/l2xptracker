"""Synthetic index controls and selected captured foreground diagnostics."""
import json
import unittest
from unittest.mock import patch

import numpy as np
from glyph_failure_audit import threshold_failure,word_failures
from reviewed_native_audit import item_comparison,shot_comparison
from test_reviewed_06354_foregrounds import cases


class GlyphFailureAuditTests(unittest.TestCase):
    def test_independent_threshold_statuses_with_exact_indexes(self):
        low=np.ones((9,3),bool)
        high=low.copy();high[1,1]=False
        low_key=np.packbits(low).tobytes()
        high_key=np.packbits(high).tobytes()
        for a,b,expected in (
            (set(),{'private'},('missing','unique','not_comparable')),
            ({'private'},set(),('unique','missing','not_comparable')),
            ({'private','other'},{'private'},('ambiguous','unique','not_comparable')),
            ({'private'},{'private','other'},('unique','ambiguous','not_comparable')),
            ({'private'},{'other'},('unique','unique','conflict')),
            ({'private'},{'private'},('unique','unique','agree')),
        ):
            with self.subTest(expected=expected),patch('glyph_failure_audit.profile_index',
                    side_effect=[{3:{low_key:a}},{3:{high_key:b}}]) as index:
                report=threshold_failure(low,high,'consumable')
                self.assertEqual(report,dict(reason='compared',**dict(zip(('low','high','relation'),expected))))
                self.assertEqual(index.call_args_list[0].args,('consumable',230,9))
                self.assertEqual(index.call_args_list[1].args,('consumable',250,9))
                self.assertNotIn('private',json.dumps(report))

    def test_structural_failures_do_not_search_indexes(self):
        low=np.ones((9,3),bool)
        high=low.copy();high[:,0]=False
        for a,b,profile,reason in (
            (low,high,'invalid','unsupported_profile'),
            (low,high,'item','boundary'),
            (high,low,'item','non_nested'),
            (low,high[:8],'item','geometry'),
        ):
            with patch('glyph_failure_audit.profile_index') as index:
                self.assertEqual(threshold_failure(a,b,profile),dict(reason=reason))
                index.assert_not_called()

    def test_only_failed_tokens_are_examined(self):
        mask=np.ones((9,9),bool)
        tokens=(('private','verified'),(None,'no_common_segmentation'),(None,'ambiguous_segmentation'))
        with patch('glyph_failure_audit.paired_word_details') as paired,patch(
                'glyph_failure_audit.threshold_failure',return_value={'reason':'boundary'}) as audit:
            report=word_failures(mask,mask,[(0,2),(3,5),(6,9)],'item',prefix_count=2,paired_results=tokens)
            self.assertEqual(audit.call_count,2)
            paired.assert_not_called()
            self.assertEqual(report,[dict(position=1,role='prefix',paired_reason='no_common_segmentation',thresholds={'reason':'boundary'}),
                                     dict(position=2,role='body',paired_reason='ambiguous_segmentation',thresholds={'reason':'boundary'})])
            self.assertNotIn('private',json.dumps(report))
            with self.assertRaises(ValueError):
                word_failures(mask,mask,[(0,2)],'item',paired_results=tokens)

    def test_captured_failures_remain_localized_without_authorizing_candidates(self):
        shot_positions={2:[1],4:[2],5:[1],6:[1],9:[]}
        seen_shots=set();seen_items=set()
        for source,index,kind,label,row,_,_ in cases():
            if kind=='shot':
                report=shot_comparison(row,('shot','You','Soulshot: D Grade',1,0))
                failures=report['word_failures']
                self.assertEqual([f['position'] for f in failures],shot_positions[index])
                self.assertEqual(report['paired_line'],'correct' if index==9 else 'abstained')
                seen_shots.add(index)
            elif kind=='item':
                report=item_comparison(row,('item','You',label,1,0))
                failures=report['word_failures']
                self.assertTrue(failures)
                self.assertTrue(any(f['role']==('prefix' if label=='Animal Bone' else 'body') for f in failures))
                self.assertEqual(report['context_alternate'],'correct' if label=='Animal Bone' else 'abstained')
                seen_items.add(label)
            else:continue
            for f in failures:
                self.assertIn(f['thresholds']['reason'],('compared','boundary'))
                if f['thresholds']['reason']=='compared':
                    self.assertIn(f['thresholds']['relation'],('agree','conflict','not_comparable'))
            print('06354 glyph failure audit',source,index,kind,failures)
            self.assertNotIn(label,json.dumps(failures))
        self.assertEqual(seen_shots,set(shot_positions))
        self.assertEqual(seen_items,{'Animal Bone','Animal Skin','Necklace of Devotion Chain'})

    def test_reward_failure_roles_and_numeric_gap_policy(self):
        from glyph_failure_audit import reward_token_failures
        mask=np.ones((9,25),bool)
        spans=[(i*5,i*5+3) for i in range(5)]
        paired=(('You','verified'),(None,'no_common_segmentation'),('earned','verified'),
                (None,'no_common_segmentation'),('Adena.','verified'))
        alternate=(('You','strict'),('have','independent_agreement'),('earned','strict'),
                   (None,'no_common_segmentation'),('Adena.','strict'))
        with patch('glyph_failure_audit.threshold_failure',return_value={'reason':'compared'}) as audit:
            result=reward_token_failures(mask,mask,spans,'adena',paired,alternate)
            self.assertEqual([r['role'] for r in result],['context','number'])
            self.assertEqual([r['alternate_readable'] for r in result],[True,False])
            self.assertEqual([c.kwargs['max_gap'] for c in audit.call_args_list],[3,4])
        changed=list(alternate);changed[3]=('78','independent_agreement')
        with self.assertRaisesRegex(ValueError,'changed strict token'):
            reward_token_failures(mask,mask,spans,'adena',paired,changed)

    def test_fresh_numeric_token_failures_never_leak_labels_or_infer_amounts(self):
        from test_reviewed_06355_0415_foregrounds import cases as fresh
        from reviewed_native_audit import numeric_comparison
        seen=[]
        for i,p,event,row,_,_ in fresh():
            if event[0] not in ('xp','adena'):continue
            report=numeric_comparison(row,p,event)
            failures=report['word_failures']
            if i==1:self.assertIsNone(failures)
            else:
                self.assertIsInstance(failures,list)
                self.assertTrue(all(not f['alternate_readable'] for f in failures if f['role']=='number'))
                if i in (6,7,10,18):self.assertTrue(any(f['role']=='context' for f in failures))
                self.assertNotIn('Adena.',json.dumps(failures))
                self.assertNotIn('acquired',json.dumps(failures))
            seen.append(i)
            print('fresh token coverage',i,failures)
        self.assertEqual(seen,[1,6,7,10,18])
