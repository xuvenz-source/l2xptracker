"""Green foreground regression cohort, 0.63.53 12:35 UTC.

Exact 230/250 masks and recorded OCR strings; no background pixels.
Not an exact prepared-input OCR replay or new acceptance authority.
"""
import base64,hashlib,zlib,unittest
import numpy as np
from shared_item import item_candidate,corroborated,item_mask_reader

META=[
(1,'Charcoal',('You have obtained Charepal.','You heave obtained Charcoal,','You have obtained Charcoal,')),
(2,'Charcoal',('You have obtained Charenal.','You heave obtained Charcoal,','You have obtained Charcoal,')),
(3,'Blue Diamond Necklace Gem',('You haye obtained Blue Ciamond Necklace Gem.','You heave obtained Blue Ciameond Necklace Gem.','You haye obtained Blue Ciamond Hecklace Gem,')),
(10,'Charcoal',('You haye obtained Charcoal.','You heave obtained Charcoal,','You haye obtained Charcoal,')),
(11,'Blue Coral Ring',('You have obtained Blue Coral Ring.','You have obtained Blue Coral Ring,')),
(12,'Thread',('You haye obtained Thread.','You heave obtained Thread,','You have obtained Thread.')),
]
DATA='eNrt2j1P20AcBvD/mRNxUJpeThEKVZRezEldGFDFwMBwSV3qTC1jt5apjDBltHmNUaEx6tihQv0A/QhUZWHtB6gQ6gdAncpS9ZzEUFNfHFBQK3oeiA2XKC/303PPBYDbepgARueWYQBWFvIUKYYarPsnTOQPQlh47irGskPx8dskLH5dnio1yXh5YbPz0EnHM8psE0QW48DApukx8JhiKNkgFt5j9W3DCSyMRYBZW/W66q0CrZ1WH2f508AwLGeVOoqhuGqbAbhkv7XHTQ9RXhvjqrcAWdh5DdC2GwQL4VOWpYrXhUbuGJMij3YnPrSW35ftpdHSEgN9aDMqMxCaGemamU0xY3TMoAszqL8ZCM20BzGDhm4GumZIZAZQfzO5jpmX2ow2M+ycyfZyxv5rOUOulzOgc0ab0TkziBmdM9pMZKbpQma9c1lyYVXeVpRmLAEG6VzmBNTC3yhzpsAfIVR+vjZewdU1vpubJiPjLxJzBpuUiVXPYk5gtFlRuNgEp5WcMxnZJmoioEXHy1KTORZe4XbcTCMyU/RP2b7jj3Hx9my0wO8b2e+WImfGbJdQbm9QVherPjUR9gqXzIgwZygWngVmg1rYJ5Osxn2AOrTaMTN2lDPNnXxmfamQs1+Rrdz2zPRxJW87evbdLjOkayZ/TTOxnDk3k080E8uZnhnTk2ZIsplezkgzEJkxpBmGV7CtyBmcagauYCbKmZ4ZkGYA8VaCmfOcae7kIjOboZmDSk6b0WuzYfSZIe+bNW6mz0Q5k95nbN1ntBndZ3Sf0WYur83Qsfy4D9PNyLVZeOWRxAlTDc08gJNen3mC4OSd8KfmEsYuhDnDxVERB5ZtUi7cI8REYKXlTNhnRN1tzzmBwszDMGcmoj5TnXcod1yFmdLvazOyz7PyiSS8BYVOzuT2OjmzYQlsBhQ3aIIxlJFm5isjb6I+gz63loxi68uVPpsbOMp60g/dzMEQzPy5BwCLKjPx7zSlAzcbmjH658yFmVmlmYu95rDPVOv9zMBgZmJ7zbLPYFCaie01h2Y+/RtmSnrSD9XMTzmlMAy0NjNF757pZvDUwtZd5dDY9zNGgTFHueCL5QySJYQL6Lc2i8zAunO2p1wYxfqMW+fCJzBQn6nKZ+6rhsbNED9zb8bV002bUZuJ9Zl0M+d9JjQjUsz0+ow0Aylm0IWZHylmYDAzsf8DqFJIMxP1GeKP/m9mfgF7Yuuy'

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=9840 or hashlib.sha256(raw).hexdigest()!='dd88016fec84162a05fbad549ad6f67051b0666c66975c35c0d2abae828f315b':
        raise ValueError('06353 green mask integrity')
    size=(19*345+7)//8
    for i,(number,name,reads) in enumerate(META):
        lo,hi=(np.unpackbits(np.frombuffer(raw[(2*i+j)*size:(2*i+j+1)*size],np.uint8),count=19*345).reshape(19,345).astype(bool) for j in (0,1))
        if np.any(hi&~lo):raise ValueError('Threshold nesting')
        row=np.zeros((19,345,3),np.uint8)
        row[lo]=(0,249,0);row[hi]=(0,255,0)
        yield number,name,reads,row,lo,hi

class Bundle06353GreenTests(unittest.TestCase):
    def test_exact_green_foregrounds_and_native_candidates(self):
        for number,name,reads,row,lo,hi in cases():
            with self.subTest(row=number):
                a,b=item_mask_reader(row,'item')()
                np.testing.assert_array_equal(a,lo)
                np.testing.assert_array_equal(b,hi)
                candidate=item_candidate(row,'item')
                if number in (1,2):
                    self.assertEqual(candidate,('You have obtained Charcoal.',('implicit',('You','Charcoal',1))))
                    self.assertIsNone(corroborated(candidate,reads))
                if candidate is not None:
                    self.assertEqual(candidate[1][1],('You',name,1))

    def test_strict_token_audit_matches_complete_native_verification(self):
        from glyph_gap_audit import audit_personal_item
        from shared_item import strict_item_candidate
        for number,name,reads,row,_,_ in cases():
            with self.subTest(row=number):
                transcript=f'You have obtained {name}.'
                result=audit_personal_item(row,'item',transcript)
                candidate=(transcript,('implicit',('You',name,1)))
                self.assertEqual(result['status']=='verified',
                                 strict_item_candidate(row,'item',candidate)==transcript)
                if result['tokens']:
                    self.assertEqual([t['expected'] for t in result['tokens']],transcript.split())
                    self.assertTrue(all(('gap' in t)==(t['status']!='verified') for t in result['tokens']))
                print('06353 strict item audit',number,result)

    def test_charcoal_dispute_is_context_segmentation_not_item_name(self):
        from glyph_gap_audit import audit_personal_item
        for number,name,reads,row,_,_ in cases():
            if number not in (1,2):continue
            result=audit_personal_item(row,'item','You have obtained Charcoal.')
            tokens=result['tokens']
            self.assertEqual([t['status'] for t in tokens],
                             ['verified','abstained','verified','verified'])
            self.assertEqual(tokens[1]['reason'],'no_common_segmentation')
            self.assertEqual(tokens[1]['gap']['low']['status'],'verified')
            self.assertEqual(tokens[1]['gap']['high']['status'],'verified')
            self.assertEqual(tokens[-1]['expected'],'Charcoal.')

    def test_context_shadow_observes_review_only_with_no_event_or_ocr_change(self):
        from unittest.mock import patch,Mock
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        from performance_stats import PerformanceStats
        from contextual_words import personal_item_context_details
        for number,name,reads,row,_,_ in cases():
            if number not in (1,2):continue
            stats=PerformanceStats()
            with patch('tracker.tahoma_active',return_value=True),patch('experimental_tahoma.active',return_value=True),patch(
                    'contextual_words.personal_item_context_details',wraps=personal_item_context_details) as context,patch(
                    'tracker.single_ocr',side_effect=reads) as ocr:
                baseline=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                context.assert_not_called()
                calls=ocr.call_count
            self.assertEqual(baseline[0][0],'uncertain:item')
            with patch('tracker.tahoma_active',return_value=True),patch('experimental_tahoma.active',return_value=True),patch(
                    'contextual_words.personal_item_context_details',wraps=personal_item_context_details) as context,patch(
                    'performance_stats.performance',stats),patch('experimental_tahoma.count') as count,patch(
                    'tracker.single_ocr',side_effect=reads) as ocr:
                actual=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True,evidence=Mock()))
                context.assert_called_once()
                count.assert_any_call('context_item_review_pooled_agree')
                self.assertEqual(ocr.call_count,calls)
            self.assertEqual(actual,baseline)
            self.assertEqual(stats.report()['operations']['recognition_context_item_shadow']['calls'],1)

    def test_context_shadow_counter_labels_are_bounded_and_errors_are_isolated(self):
        from unittest.mock import patch
        from experimental_tahoma import compare_item_context
        _,name,_,row,_,_=next(cases())
        pooled=('You',name,1)
        for result,labels in (
                ((None,'arbitrary private value'),('context_item_review_abstain','context_item_review_reason_unknown')),
                ((('You','Wrong',1),'candidate'),('context_item_review_pooled_disagree',))):
            with patch('experimental_tahoma.active',return_value=True),patch(
                    'experimental_tahoma.count') as count,patch('contextual_words.personal_item_context_details',return_value=result):
                self.assertIsNone(compare_item_context(row,pooled))
                self.assertEqual([c.args[0] for c in count.call_args_list],list(labels))
        with patch('experimental_tahoma.active',return_value=True),patch('experimental_tahoma.count') as count,patch(
                'contextual_words.personal_item_context_details',side_effect=RuntimeError('fixture')):
            self.assertIsNone(compare_item_context(row,pooled))
            count.assert_called_once_with('context_item_review_error')
        with patch('experimental_tahoma.active',return_value=False),patch('contextual_words.personal_item_context_details') as read:
            self.assertIsNone(compare_item_context(row,pooled))
            read.assert_not_called()
