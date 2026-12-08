import unittest
from unittest.mock import patch
from reviewed_colour_shadow import RECORDS,colour_index,blue_candidate,green_candidate
from reviewed_character_overlay import collect,compare
from test_reviewed_character_overlay import cohort
from paired_glyphs import profile_index

class ReviewedColourShadowTests(unittest.TestCase):
    def test_fixed_records_match_validated_training_and_control_replay(self):
        rows=list(cohort());training=[r for r in rows if r[0] not in (('1529',9),('1529',7))]
        indexes,report=collect(training)
        self.assertEqual(set(RECORDS),{(a['profile'],a['threshold'],a['height'],a['label'],a['width'],
                                      a['packed_hex'],tuple(a['sources'])) for a in report['added']})
        for p,t,h in indexes:
            self.assertEqual(colour_index(p,t),indexes[p,t,h])
        correct=[]
        for source,p,row,transcript,_ in rows:
            reader=blue_candidate if p=='consumable' else green_candidate
            actual=reader(row)
            self.assertEqual(actual,compare(row,p,indexes))
            if actual[0] is not None:
                expected='Use Soulshot: D Grade.' if p=='consumable' else ('You',transcript[len('You have obtained '):-1],1)
                self.assertEqual(actual[0],expected)
                correct.append(source)
        self.assertEqual(set(correct),{('1529',i) for i in (2,4,5,6,7,8,9)})

    def test_blue_retry_is_only_for_missing_strict_token_segmentation(self):
        import experimental_tahoma as e
        for reason,tokens,expected in (
            ('unresolved',(('Use','verified'),(None,'no_common_segmentation')),1),
            ('unresolved',((None,'ambiguous_segmentation'),(None,'no_common_segmentation')),0),
            ('word_bounds',(),0),
            ('candidate',(('Use','verified'),),0),
        ):
            with patch.object(e,'active',return_value=True),patch.object(e,'count'),patch(
                'shared_consumable._blue_layout',return_value=None),patch(
                'shared_consumable.strict_shot_token_audit',return_value=(None,reason,tokens)),patch.object(
                e,'compare_reviewed_blue') as shadow:
                e.compare_shot_tokens(None)
                self.assertEqual(shadow.call_count,expected)

    def test_green_retry_is_only_for_missing_name_segmentation(self):
        import experimental_tahoma as e
        pooled=('You','Animal Skin',1)
        for candidate,reason,expected in ((None,'name_no_common_segmentation',1),
                (None,'context_no_common_segmentation',0),(None,'name_ambiguous_segmentation',0),
                (pooled,'candidate',0)):
            with patch.object(e,'active',return_value=True),patch.object(e,'count'),patch(
                'contextual_words.personal_item_context_details',return_value=(candidate,reason)),patch.object(
                e,'compare_reviewed_green_name') as shadow:
                layout=lambda:None
                e.compare_item_context(None,pooled,_layout_for=layout)
                self.assertEqual(shadow.call_count,expected)
                if expected:shadow.assert_called_once_with(None,pooled,_layout_for=layout)

    def test_shadow_counters_never_include_candidate_names_or_return_values(self):
        import experimental_tahoma as e
        with patch.object(e,'active',return_value=True),patch.object(e,'count') as count,patch(
                'reviewed_colour_shadow.blue_candidate',return_value=('Use Soulshot: D Grade.','candidate')):
            self.assertIsNone(e.compare_reviewed_blue(None))
            count.assert_called_once_with('reviewed_blue_unconfirmed')
        with patch.object(e,'active',return_value=True),patch.object(e,'count') as count,patch(
                'reviewed_colour_shadow.green_candidate',return_value=(('You','Animal Skin',1),'candidate')):
            self.assertIsNone(e.compare_reviewed_green_name(None,('You','Animal Skin',1)))
            count.assert_called_once_with('reviewed_green_name_pooled_agree')
        for reader,path,args in ((e.compare_reviewed_blue,'blue_candidate',(None,)),
                                 (e.compare_reviewed_green_name,'green_candidate',(None,None))):
            with patch.object(e,'active',return_value=True),patch.object(e,'count') as count,patch(
                    'reviewed_colour_shadow.'+path,side_effect=RuntimeError('private')):
                self.assertIsNone(reader(*args))
                self.assertTrue(count.call_args.args[0].endswith('_error'))
            with patch.object(e,'active',return_value=False),patch('reviewed_colour_shadow.'+path) as read:
                self.assertIsNone(reader(*args));read.assert_not_called()
