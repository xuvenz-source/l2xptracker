"""Independent 0902 chat review: exact paired masks, not raw RGB replay."""
import base64,hashlib,json,zlib,unittest
from pathlib import Path
import numpy as np
from chat_native import colour_mask
from replay_diagnostic_zip import validate_labels
from reviewed_native_audit import numeric_comparison,item_comparison
from paired_reward_glyphs import _reward_geometry

DATA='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'
DIGEST='b83dae122414c4d13663222c60b8fb293d8ba45c9554d58bc316e6dc5b2c50c6'
def cases():
    doc=json.loads((Path(__file__).parent/'fixtures'/'reviewed_chat_06355_0902_bundle.json').read_text())
    labels=validate_labels(doc,DIGEST,[f'row-{i:02}' for i in range(1,14)])
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=21148 or hashlib.sha256(raw).hexdigest()!='524df02feff034c091c6d3de50121f5ce1a75bea12955e5ff8f5345341046d73':
        raise ValueError('0902 mask integrity')
    offset=0
    for i in range(1,14):
        h=18 if i in (1,7) else 19
        size=(h*345+7)//8
        lo,hi=(np.unpackbits(np.frombuffer(raw[offset+j*size:offset+(j+1)*size],np.uint8),count=h*345).reshape(h,345).astype(bool) for j in (0,1))
        offset+=2*size
        if np.any(hi&~lo):raise ValueError('Threshold nesting')
        p='xp' if i<=5 else 'adena'
        row=np.zeros((h,345,3),np.uint8)
        row[lo]=(244,0,244) if p=='xp' else (194,194,0)
        row[hi]=(255,0,255) if p=='xp' else (255,255,0)
        yield i,p,labels[f'row-{i:02}']['event'],row,lo,hi
    if offset!=len(raw):raise ValueError('Trailing mask data')

class Fresh0902ForegroundTests(unittest.TestCase):
    def test_all_independent_labels_and_mask_reconstruction(self):
        seen=[]
        for i,p,event,row,lo,hi in cases():
            thresholds=(235,245) if p=='xp' else (180,195)
            for th,expected in zip(thresholds,(lo,hi)):
                np.testing.assert_array_equal(colour_mask(row,p,th),expected)
            seen.append(event)
        self.assertEqual(len(seen),13)
        self.assertEqual(seen[0],seen[2])
        self.assertEqual(seen[0],['xp','You','XP / SP',701,34])
        self.assertEqual(sum(e[3] for e in seen if e[0]=='adena'),1382)

    def test_partial_sp_geometry_is_intact_not_earlier_bottom_clipping(self):
        samples={i:(event,row,lo,hi) for i,p,event,row,lo,hi in cases() if p=='xp'}
        for i in (1,3):
            event,row,lo,hi=samples[i]
            for mask in (lo,hi):
                y,x=np.where(mask)
                self.assertEqual((y.max()-y.min()+1,x.min(),x.max()),(12,23,230))
                self.assertFalse(mask[0].any() or mask[-1].any())
            report=numeric_comparison(row,'xp',event)
            print('0902 partial/control',i,report)
            self.assertNotEqual(report['layout'],'edge_pixels')

    def test_replay_fixed_candidates_on_all_fresh_controls(self):
        for i,p,event,row,_,_ in cases():
            report=item_comparison(row,event) if event[0]=='item' else numeric_comparison(row,p,event)
            print('0902 paired',i,p,{k:v for k,v in report.items() if isinstance(v,str)})
            # No training or credit decisions from this comparison. A wrong
            # candidate must be recorded and investigated, not silently fixed.
            self.assertIn('context_alternate',report)

    def test_context_overlay_records_are_bound_to_reviewed_original_spans(self):
        from reviewed_xp_context import RECORDS,lower_context_index
        from paired_glyphs import profile_index
        _,_,_,row,_,_=next(c for c in cases() if c[0]==1)
        (low,high,spans),reason=_reward_geometry(row,'xp')
        self.assertEqual(reason,'layout_verified')
        annotations=((1,13,19),(4,0,5),(4,7,12))
        base=profile_index('xp',235,12);expanded=lower_context_index()
        for (label,w,bits),(pos,a,b) in zip(RECORDS,annotations):
            x,y=spans[pos];word=low[:,x:y]
            self.assertEqual(w,b-a)
            self.assertFalse((a and word[:,a-1].any()) or (b<word.shape[1] and word[:,b].any()))
            self.assertEqual(np.packbits(word[:,a:b]).tobytes().hex(),bits)
            old=base.get(w,{}).get(bytes.fromhex(bits))
            self.assertEqual(expanded[w][bytes.fromhex(bits)],old if old is not None else {label})

    def test_context_overlay_is_comparison_only_and_preserves_numeric_slots(self):
        from reviewed_xp_context import candidate
        from contextual_glyph_replay import reward_details
        from test_reviewed_06355_0415_foregrounds import cases as previous
        from paired_reward_glyphs import audit_reward_tokens
        from reviewed_native_audit import status
        from unittest.mock import patch
        from paired_glyphs import paired_word_details
        for cohort,rows in (('0902',cases()),('0415',previous())):
            for i,p,event,row,_,_ in rows:
                if event[0]!='xp':continue
                expected=tuple(event[3:5]);baseline=reward_details(row,p,alternate=True)[0]
                with patch('reviewed_xp_context.paired_word_details',wraps=paired_word_details) as numeric:
                    actual,reason=candidate(row)
                    if actual is not None:
                        tokens,_=audit_reward_tokens(row,p)
                        self.assertEqual([v for v,_ in (tokens[3],tokens[6])],list(map(str,expected)))
                        self.assertEqual(numeric.call_count,2)
                        self.assertTrue(all(c.kwargs=={'max_gap':4} for c in numeric.call_args_list))
                self.assertEqual(actual,None if (cohort,i)==('0415',1) else expected,(cohort,i))
                if baseline is not None:self.assertEqual(actual,baseline)
                print('reviewed XP context',cohort,i,status(actual,expected),reason)


    def test_reviewed_xp_transition_matrix_on_retained_foregrounds(self):
        from reviewed_native_audit import reviewed_xp_summary,status
        from reviewed_xp_context import candidate
        from contextual_glyph_replay import reward_details
        from test_reviewed_06355_0415_foregrounds import cases as previous
        rows=[]
        for cohort in (cases(),previous()):
            for i,p,event,row,_,_ in cohort:
                if event[0]!='xp':continue
                expected=tuple(event[3:5])
                before=reward_details(row,p,alternate=True)[0]
                after=candidate(row)[0]
                rows.append(dict(kind='xp',status='compared',comparison={
                    'context_alternate':status(before,expected),
                    'reviewed_xp_context':status(after,expected)}))
        result=reviewed_xp_summary(rows)[0]
        self.assertEqual(result['rows'],len(rows))
        self.assertEqual(result['comparable'],len(rows))
        self.assertEqual(sum(r['count'] for r in result['counts']),len(rows))
        self.assertTrue(any(r['baseline']=='abstained' and r['alternate']=='correct' for r in result['counts']))
        self.assertFalse(any(r['alternate']=='wrong' for r in result['counts']))
        self.assertFalse(any(r['baseline']=='correct' and r['alternate']!='correct' for r in result['counts']))
        print('Reviewed XP retained-mask transitions',result)
