"""Fresh 0415 observations, exact paired thresholds, not raw RGB/OCR replay."""
import base64,hashlib,json,zlib,unittest
from pathlib import Path
import numpy as np
from chat_native import colour_mask
from shared_item import item_mask_reader
from contextual_glyph_replay import reward_details,personal_item_context_details
from reviewed_yellow_shadow import numeric_candidate,name_candidate
from reviewed_colour_shadow import blue_candidate,green_candidate
from shared_consumable import strict_shot_token_audit
from reviewed_native_audit import status
from replay_diagnostic_zip import validate_labels

META=[(1,'xp',14,345),(2,'adena',14,345),(3,'adena',14,345),(4,'adena',14,345),
      (5,'shot',17,345),(6,'adena',17,345),(7,'xp',17,345),(8,'shot',17,345),
      (10,'xp',17,345),(11,'item',17,345),(12,'adena',17,345),(13,'adena',17,345),(18,'adena',17,345)]
DATA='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'
DIGEST='4b8e2e189ecc3b9f198780bacc53d7c7001743faf13ba2f0bd9e58494cb64947'

def labels():
    doc=json.loads((Path(__file__).parent/'fixtures'/'reviewed_chat_06355_0415.json').read_text(encoding='utf-8'))
    return validate_labels(doc,DIGEST,[f'row-{i:02}' for i in range(1,26)])

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=18044 or hashlib.sha256(raw).hexdigest()!='22b2aa249045336464e4c035120b9bc22dd22d3f073a46645449a81a5fe87052':
        raise ValueError('0415 foreground integrity')
    annotations=labels();offset=0
    for index,profile,h,w in META:
        size=(h*w+7)//8
        lo,hi=(np.unpackbits(np.frombuffer(raw[offset+j*size:offset+(j+1)*size],np.uint8),count=h*w).reshape(h,w).astype(bool) for j in (0,1))
        offset+=2*size
        if np.any(hi&~lo):raise ValueError('Threshold nesting')
        row=np.zeros((h,w,3),np.uint8)
        lower,upper={'xp':((244,0,244),(255,0,255)),'adena':((194,194,0),(255,255,0)),
                     'shot':((0,170,249),(0,170,255)),'item':((0,249,0),(0,255,0))}[profile]
        row[lo]=lower;row[hi]=upper
        yield index,profile,annotations[f'row-{index:02}']['event'],row,lo,hi
    if offset!=len(raw):raise ValueError('Trailing mask data')

class Fresh0415ForegroundTests(unittest.TestCase):
    def test_archive_bound_independent_semantics(self):
        a=labels()
        self.assertEqual(len(a),25)
        self.assertEqual(a['row-01']['event'],['xp','You','XP / SP',350,17])
        self.assertEqual(a['row-06']['event'],['adena','You','Adena',78,0])
        self.assertEqual(a['row-03']['event'],['item','You','Black Cross Badge',1,0])

    def test_paired_replay_preserves_exact_masks_and_reports_fresh_outcomes(self):
        seen=[]
        for index,p,event,row,lo,hi in cases():
            seen.append(index)
            if p=='item':
                masks=item_mask_reader(row,p)()
            else:
                ts={'xp':(235,245),'adena':(180,195),'shot':(230,250)}[p]
                masks=tuple(colour_mask(row,p,t) for t in ts)
            for actual,expected in zip(masks,(lo,hi)):
                np.testing.assert_array_equal(actual,expected)
            if event[0] in ('xp','adena'):
                expected=tuple(event[3:5]) if p=='xp' else (event[3],)
                before,reason,_=reward_details(row,p)
                alternate,why,_=reward_details(row,p,alternate=True)
                after,after_reason=numeric_candidate(row) if p=='adena' else (alternate,why)
            elif p=='shot':
                expected='Use '+event[2]+'.'
                before,reason,_=strict_shot_token_audit(row)
                after,after_reason=blue_candidate(row)
            else:
                expected=tuple(event[1:4])
                before,reason=personal_item_context_details(row,p)
                after,after_reason=(name_candidate if p=='adena' else green_candidate)(row)
            # Preserve all outcomes for the first fresh comparison, including
            # a wrong candidate if one appears. Do not train from these rows.
            print('0415 paired',index,p,status(before,expected),reason,status(after,expected),after_reason)
        self.assertEqual(seen,[i for i,_,_,_ in META])

    def test_fresh_reviewed_candidate_outcomes_are_pinned(self):
        # Baseline and fixed shadow results from successful CI48236139036.
        expected={1:('abstained','abstained','edge_pixels'),
                  2:('abstained','abstained','layout'),
                  3:('abstained','abstained','layout'),
                  4:('abstained','abstained','layout'),
                  5:('abstained','abstained','unresolved'),
                  6:('abstained','abstained','context_no_common_segmentation'),
                  7:('abstained','correct','context_no_common_segmentation'),
                  8:('correct','correct','candidate'),
                  10:('abstained','correct','context_no_common_segmentation'),
                  11:('abstained','abstained','name_no_common_segmentation'),
                  12:('abstained','correct','name_no_common_segmentation'),
                  13:('abstained','abstained','name_no_common_segmentation'),
                  18:('abstained','abstained','context_no_common_segmentation')}
        seen=set()
        for i,p,event,row,_,_ in cases():
            seen.add(i)
            if event[0] in ('xp','adena'):
                target=tuple(event[3:5]) if p=='xp' else (event[3],)
                before,reason,_=reward_details(row,p)
                after=(numeric_candidate(row)[0] if p=='adena' else reward_details(row,p,alternate=True)[0])
            elif p=='shot':
                target='Use '+event[2]+'.'
                before,reason,_=strict_shot_token_audit(row)
                after=blue_candidate(row)[0]
            else:
                target=tuple(event[1:4])
                before,reason=personal_item_context_details(row,p)
                after=(name_candidate if p=='adena' else green_candidate)(row)[0]
            self.assertEqual((status(before,target),status(after,target),reason),expected[i],i)
        self.assertEqual(seen,set(expected))

    def test_partial_xp_edge_veto_localizes_original_masks_without_repair(self):
        from reviewed_native_audit import reward_edge_audit,numeric_comparison
        row=next(row for i,_,_,row,_,_ in cases() if i==1)
        original=row.copy()
        event=labels()['row-01']['event']
        result=numeric_comparison(row,'xp',event)
        self.assertEqual(result['layout'],'edge_pixels')
        self.assertEqual(result['paired'],'abstained')
        audit=result['edge_audit']
        self.assertEqual(audit,reward_edge_audit(row,'xp'))
        self.assertEqual([r['threshold'] for r in audit],[235,245])
        self.assertTrue(any(r['top'] or r['bottom'] or r['left'] or r['right'] for r in audit))
        print('0415 partial XP original edge occupancy',audit)
        np.testing.assert_array_equal(row,original)

    def test_edge_audit_distinguishes_bottom_side_and_empty_without_numeric_truth(self):
        from reviewed_native_audit import reward_edge_audit
        row=np.zeros((17,30,3),np.uint8)
        row[-1,7:10]=(244,0,244);row[2:5,0]=(255,0,255)
        low,high=reward_edge_audit(row,'xp')
        self.assertEqual((low['top'],low['bottom'],low['left'],low['right']), (0,3,3,0))
        self.assertEqual((high['top'],high['bottom'],high['left'],high['right']), (0,0,3,0))
        self.assertEqual((low['first_ink_row'],low['last_ink_row'],low['occupied_height']), (2,16,15))
        self.assertEqual(high['occupied_height'],3)
        empty=reward_edge_audit(np.zeros_like(row),'xp')
        self.assertTrue(all(r['occupied_height']==0 and r['first_ink_row'] is None for r in empty))

    def test_clipped_badge_rows_and_later_intact_controls_share_word_extents(self):
        from reviewed_native_audit import item_geometry_audit
        from shared_item import _aligned_item_layout
        from chat_native import parts
        by_id={i:(p,row,lo,hi) for i,p,_,row,lo,hi in cases()}
        for index,control,bottom_counts in ((2,12,(2,1)),(3,13,(2,2)),(4,12,(2,2))):
            p,row,lo,hi=by_id[index]
            _,valid,clo,chi=by_id[control]
            audit=item_geometry_audit(row,p)
            self.assertEqual(audit['status'],'edge_pixels')
            self.assertEqual(tuple(v['bottom'] for v in audit['thresholds']),bottom_counts)
            self.assertEqual(tuple(v['height'] for v in audit['thresholds']),(11,11))
            self.assertIsNone(_aligned_item_layout(row,p))
            good=item_geometry_audit(valid,p)
            self.assertEqual(good['status'],'layout_verified')
            self.assertEqual(tuple(v['height'] for v in good['thresholds']),(12,12))
            for a,b in ((lo,clo),(hi,chi)):
                self.assertEqual(parts(a,4),parts(b,4))

    def test_item_geometry_audit_reports_distinct_gate_failures_without_decoding(self):
        from reviewed_native_audit import item_geometry_audit
        from shared_item import _item_layout_details,_aligned_item_layout
        row=np.zeros((19,100,3),np.uint8)
        for x in (10,25,40,55):
            row[4:13,x:x+9]=(255,255,0)
        def check(image,reason):
            self.assertEqual(_item_layout_details(image,'adena')[1],reason)
            self.assertEqual(item_geometry_audit(image,'adena')['status'],reason)
            self.assertEqual(_aligned_item_layout(image,'adena') is None,reason!='layout_verified')
        check(row,'layout_verified')
        check(np.zeros_like(row),'glyph_height')
        changed=row.copy();changed[-1,10]=(255,255,0);check(changed,'edge_pixels')
        changed=row.copy();changed[4,10:19]=(190,190,0);changed[4,25:34]=(190,190,0)
        changed[4,40:49]=(190,190,0);changed[4,55:64]=(190,190,0)
        # Preserve a valid high-mask glyph height but move the baseline.
        changed[:]=0
        changed[3:15,10:19]=(190,190,0)
        changed[4:13,10:19]=(255,255,0)
        check(changed,'threshold_geometry')
        changed=row.copy();changed[4:13,19]=(190,190,0);check(changed,'word_bounds')
        changed=row.copy();changed[:,55:64]=0;changed[4:13,70:79]=(255,255,0)
        check(changed,'word_spacing')
