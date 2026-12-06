import hashlib
import unittest
import numpy as np
from yellow_stack_06346_data import cases
from yellow_stack_06346_replay import run_replay
from shared_item import shadow_stack_corroboration

# Hashes calculated directly from the original archived raw.png foregrounds.
HASHES={
'0913/1':'41bc40d54b8c68b366e5e9a72a37351e2481ab86eae927e280b2aa5cd578110f',
'0913/2':'a801e76624877b91a7c1800ed567654911caa81d3b7b9266d914151c0f55a2fd',
'0913/3':'160f2b16e977eec989b791bce3da09d1ce242e7c2e30538a7b86ff794d705aa2',
'0913/5':'e9d2998d32f794d13fe7a9f7ed24772fcbdbd9e9f44f4004a54e3ffad2af552b',
'0913/6':'f18a4f50e2b594c78f5b98fd7a2abafbc66408983d2b5e5b2eaefb864f565c63',
'0913/10':'fe8f944b35214cd69f1674b04250608c7121723b09ee35ab3cbb3c0d09075c0e',
'0913/11':'23ccd7053bd1b8df3e843fbcc09ea6d8a513a9361c33ddbf9f11ac869d4e97fa',
'0913/12':'250bea38c06042a3d86e41c54f815ef4f7fe6121feb04c36f6821f9a3b852ff3',
'1005/2':'60dd220c01b19f1d8c477cb080290188710f62e2989e4298caf6757012afcb56',
'1005/4':'0c7dda57115bd521a76af6424533bc45a93f5f91c9221fe0a9b5782281e0ffa3',
'1005/5':'7eff8cd9adc0d42cc9dd7b863ff78bf12e9a04d1d567ae1442f27a795a543c13',
'1005/6':'78746c6e9490d9b5bbab7ce00dc30e985f68b4e2146d36885b97fafdffcbfeb6',
'1005/9':'fee763613448eb77110929863675eb3b15b467df7b620e35efcbc49849010cf6',
'1005/13':'45209560f10aef7e7c29be504b4019c9c362abd8162a36f5620fc7925b4f3195',
'1005/19':'f19784faa8443e3511b56b5e2fac21321716703f5256020c69e2d0547902f417',
}


class YellowStack06346Tests(unittest.TestCase):
    def test_exact_full_row_masks_match_archive(self):
        seen={}
        for source,expected,row,reads in cases():
            self.assertEqual(row.shape,(18,345,3))
            self.assertEqual(len(reads),3)
            bits=b''.join(np.packbits(row[:,:,0]>=t).tobytes() for t in (180,195))
            seen[source]=hashlib.sha256(bits).hexdigest()
        self.assertEqual(seen,HASHES)

    def test_actual_recorded_claims_and_native_candidates(self):
        report=run_replay()
        self.assertEqual(report['cases'],15)
        rows={r['source']:r for r in report['details']}
        self.assertEqual(rows['0913/2']['reference_text_gate'],'agree')
        for source in ('0913/1','0913/3','1005/9','1005/19'):
            self.assertEqual(rows[source]['reference_text_gate'],'quantity')
        for source in ('0913/5','0913/6','0913/10','0913/12','1005/2','1005/4','1005/5','1005/6'):
            self.assertEqual(rows[source]['reference_text_gate'],'name')
        self.assertEqual(rows['0913/1']['candidate'],('You','Wooden Arrow',35))
        self.assertEqual(rows['1005/9']['candidate'],('You','Wooden Arrow',48))
        for row in rows.values():
            if row['strict'] is not None:
                self.assertEqual(row['candidate'],row['expected'])
            if row['number'] is not None:
                self.assertEqual(row['number'],row['expected'][2])
            if row['gate']=='agree':
                self.assertIsNotNone(row['strict'])
                self.assertEqual(row['candidate'],row['expected'])
        # Shadow gates are explanatory; check the actual recovery function
        # independently, including the distinction between a hint and an event.
        from item_quantity import claim
        self.assertEqual(report['production_recoveries'],1)
        self.assertEqual(rows['0913/2']['recovered'],'You have obtained 2 Varnish.')
        for source,row in rows.items():
            if source!='0913/2':self.assertIsNone(row['recovered'],source)
            if row['review_hint'] is not None:
                self.assertEqual(claim(row['review_hint']),('explicit',row['expected']))
                self.assertIsNone(row['recovered'])
        for source in ('1005/2','1005/4','1005/5'):
            self.assertIsNotNone(rows[source]['review_hint'],source)
        self.assertEqual(run_replay(),report)
        print('YELLOW STACK REPLAY:',{k:v for k,v in report.items() if k!='details'})

    def test_full_corroboration_requires_all_fields_and_full_native_line(self):
        line='You have obtained 2 Varnish.'
        candidate=(line,('explicit',('You','Varnish',2)))
        reads=['You haye obtained 2 Varnish,','You heave obtained 2 Varnish,','You hase obtained 2 Varnish,']
        self.assertEqual(shadow_stack_corroboration(candidate,line,reads),'agree')
        self.assertEqual(shadow_stack_corroboration(candidate,None,reads),'native_unverified')
        self.assertEqual(shadow_stack_corroboration(candidate,line,reads[:2]),'incomplete')
        for text,reason in (('You have obtained 2 Adena.','currency'),
                            ('Alice has obtained 2 Varnish.','recipient'),
                            ('You have obtained 2&3 Varnish.','malformed_quantity'),
                            ('You hase obtained 3 Varnish.','quantity'),
                            ('You have obtained 2 Yarnish.','name'),
                            ('You have earned 2 Varnish.','prefix'),
                            ('You hove obtained 2 Varnish.','incomplete'),
                            ('','incomplete')):
            with self.subTest(text=text):
                self.assertEqual(shadow_stack_corroboration(candidate,line,reads[:2]+[text]),reason)
        self.assertEqual(reads[2],'You hase obtained 2 Varnish,')

    def test_known_conflicting_quantity_rows_stay_in_review(self):
        from unittest.mock import patch
        from itertools import chain,repeat
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        for source,expected,row,reads in cases():
            if source not in ('0913/1','0913/3','1005/9','1005/19'):continue
            with self.subTest(source=source):
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=chain(reads,repeat(''))) as ocr:
                    outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(outcomes),1)
                self.assertEqual(outcomes[0][0],'uncertain:item')
                self.assertGreaterEqual(ocr.call_count,3)
