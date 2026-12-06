import unittest
from itertools import chain,repeat
from unittest.mock import patch
import numpy as np
from paired_glyphs import profile_index,add_yellow_variants,paired_word_details
from shared_item import recover_strict_yellow_stack,paired_personal_stack_details
from yellow_stack_06346_data import cases


class YellowStackRecoveryTests(unittest.TestCase):
    def test_yellow_v_exact_profile_and_collision_veto(self):
        bits=bytes.fromhex('82851222450a0c10')
        for t in (180,195):
            self.assertEqual(profile_index('adena',t,9)[7][bits],{'V'})
        index={7:{bits:{'Y'}}}
        add_yellow_variants(index,9,180)
        self.assertEqual(index,{7:{bits:{'Y'}}})
        mask=np.unpackbits(np.frombuffer(bits,np.uint8),count=63).reshape(9,7).astype(bool)
        self.assertEqual(paired_word_details(mask,mask,'adena')[0],'V')

    def test_same_v_shape_two_sources_only_unanimous_claim_recovers(self):
        samples={s:(row,reads) for s,_,row,reads in cases()}
        for source in ('0913/2','1005/4'):
            row,reads=samples[source]
            candidate,reason=paired_personal_stack_details(row,'adena')
            self.assertIsNotNone(candidate,(source,reason))
            self.assertEqual(candidate[1],('explicit',('You','Varnish',2)))
            self.assertEqual(recover_strict_yellow_stack(row,reads),
                             candidate[0] if source=='0913/2' else None)

    def test_live_experimental_gate_and_recorded_conflicts(self):
        from tracker import configured_ocr_rows,parse
        from chat_style import CUSTOM_COLOURS
        samples={s:(row,reads) for s,_,row,reads in cases()}
        for source in ('0913/2','1005/4','0913/1','0913/3','1005/9','1005/19'):
            row,reads=samples[source]
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=chain(reads,repeat(''))) as ocr:
                outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(outcomes),1)
                self.assertEqual(ocr.call_count,3)
                if source=='0913/2':
                    self.assertEqual(outcomes[0][0],'template_line')
                    self.assertEqual(parse(outcomes[0][1]),parse('You have obtained 2 Varnish.'))
                else:self.assertTrue(outcomes[0][0].startswith('uncertain'))
        row,reads=samples['0913/2']
        with patch('tracker.tahoma_active',return_value=False),patch('tracker.single_ocr',side_effect=chain(reads,repeat(''))),patch('shared_item.recover_strict_yellow_stack',side_effect=AssertionError('disabled')):
            self.assertNotIn(('template_line','You have obtained 2 Varnish.'),list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)))

    def test_text_conflicts_skip_native_work_and_pooled_conflict_vetoes(self):
        row,reads=next((row,reads) for s,_,row,reads in cases() if s=='0913/2')
        for text in ('','You have obtained 3 Varnish.','You have obtained 2 Yarnish.','Alice has obtained 2 Varnish.','You have obtained 2 Adena.'):
            with patch('shared_item.paired_personal_stack_details',side_effect=AssertionError('no native work')):
                self.assertIsNone(recover_strict_yellow_stack(row,reads[:2]+(text,)))
        pooled=('You have obtained 3 Varnish.',('explicit',('You','Varnish',3)))
        with patch('shared_item.paired_personal_stack_details',side_effect=AssertionError('pooled conflict')):
            self.assertIsNone(recover_strict_yellow_stack(row,reads,pooled))

    def test_no_recovery_from_unrelated_or_clipped_pixels(self):
        row,reads=next((row,reads) for s,_,row,reads in cases() if s=='0913/2')
        bad=row.copy();bad[0,0]=(255,255,0)
        for invalid in (np.zeros_like(row),bad):
            self.assertIsNone(recover_strict_yellow_stack(invalid,reads))

    def test_upper_ore_variant_recovers_native_name_without_overriding_ocr(self):
        for source,_,row,reads in cases():
            if source not in ('1005/2','1005/5'):continue
            candidate,reason=paired_personal_stack_details(row,'adena')
            self.assertIsNotNone(candidate,(source,reason))
            self.assertEqual(candidate[1],('explicit',('You','Iron Ore',2)))
            self.assertIsNone(recover_strict_yellow_stack(row,reads))
        bits=bytes.fromhex('3c428181818180423c')
        index={8:{bits:{'0'}}}
        add_yellow_variants(index,9,195)
        self.assertEqual(index[8][bits],{'0'})

    def test_native_review_suggestions_preserve_every_original_ocr_vote(self):
        from tracker import configured_ocr_rows,parse
        from chat_style import CUSTOM_COLOURS
        from review import Review,native_suggestion
        for source,expected,row,reads in cases():
            if source not in ('1005/2','1005/4','1005/5'):continue
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=chain(reads,repeat(''))):
                outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(len(outcomes),1)
            kind,text=outcomes[0]
            self.assertEqual(kind,'uncertain:item')
            for read in reads:self.assertIn(read,text)
            suggestion=native_suggestion(Review(1,'now',text,category='item'),parse)
            self.assertEqual(parse(suggestion),('item',*expected,0))

    def test_review_hint_skips_nonpersonal_nonstack_and_cash(self):
        from shared_item import strict_yellow_review_hint
        for reads in ([],[''],['You have obtained Varnish.'],['Alice has obtained 2 Varnish.'],
                      ['You have obtained 2 Varnish.','You hase obtained 2 Adena.']):
            with patch('shared_item.paired_personal_stack_details',side_effect=AssertionError('no native review work')):
                self.assertIsNone(strict_yellow_review_hint(None,reads))


    def test_recovery_and_review_share_one_decode_even_on_abstention(self):
        from shared_item import yellow_stack_reader,strict_yellow_review_hint
        row,reads=next((row,reads) for s,_,row,reads in cases() if s=='0913/2')
        # All claims agree with one another, but use the wrong acquisition verb.
        # Recovery must abstain while review may display the native candidate.
        candidate,reason=paired_personal_stack_details(row,'adena')
        self.assertIsNotNone(candidate,reason)
        reads=('You have earned 2 Varnish.',)*3
        for decoded in (candidate,None):
            with self.subTest(decoded=decoded),patch('shared_item.paired_personal_stack_details',return_value=(decoded,'test')) as decode:
                reader=yellow_stack_reader(row)
                self.assertEqual(decode.call_count,0)
                self.assertIsNone(recover_strict_yellow_stack(row,reads,_paired_for=reader))
                self.assertEqual(strict_yellow_review_hint(row,reads,_paired_for=reader),
                                 None if decoded is None else decoded[0])
                self.assertEqual(decode.call_count,1)
                # A new capture must not inherit a prior result or miss.
                fresh=yellow_stack_reader(row.copy())
                self.assertEqual(fresh(),decoded)
                self.assertEqual(decode.call_count,2)

    def test_lazy_reader_does_not_cache_decoder_exceptions(self):
        from shared_item import yellow_stack_reader
        with patch('shared_item.paired_personal_stack_details',side_effect=[ValueError('test'),(None,'missing')]) as decode:
            reader=yellow_stack_reader(None)
            with self.assertRaises(ValueError):reader()
            self.assertIsNone(reader())
            self.assertIsNone(reader())
            self.assertEqual(decode.call_count,2)

    def test_conflicting_claims_do_not_eagerly_decode(self):
        from shared_item import yellow_stack_reader,strict_yellow_review_hint
        reads=('You have obtained 2 Varnish.','You have obtained 3 Varnish.','You have obtained 2 Varnish.')
        with patch('shared_item.paired_personal_stack_details',return_value=(None,'missing')) as decode:
            reader=yellow_stack_reader(None)
            self.assertIsNone(recover_strict_yellow_stack(None,reads,_paired_for=reader))
            self.assertEqual(decode.call_count,0)
            self.assertIsNone(strict_yellow_review_hint(None,reads,_paired_for=reader))
            self.assertEqual(decode.call_count,1)
