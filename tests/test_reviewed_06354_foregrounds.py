"""Exact 0.63.54 selected foreground pairs, not original RGB or OCR inputs.

1529/1555 archive identities and reviewed semantics are in fixtures.
Only the explicitly retained thresholds are valid in reconstructed rows.
No training, full screenshots, or acceptance changes.
"""
import base64,hashlib,zlib,unittest
from collections import Counter
import numpy as np
from chat_native import colour_mask
from shared_item import item_mask_reader,item_candidate,strict_item_candidate
from shared_consumable import candidate_details,strict_shot_token_audit
from contextual_glyph_replay import reward_details,personal_item_context_details
from reviewed_native_audit import status

META=[
('1529',1,'adena',248),('1529',3,'adena',183),
('1555',2,'adena',83),('1555',3,'adena',78),('1555',4,'adena',81),
('1529',16,'adena',77),
('1529',2,'shot','D'),('1529',4,'shot','D'),('1529',5,'shot','D'),
('1529',6,'shot','D'),('1529',9,'shot','D'),
('1529',7,'item','Animal Bone'),('1529',8,'item','Animal Skin'),
('1555',1,'item','Necklace of Devotion Chain')]
DATA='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'

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=22960 or hashlib.sha256(raw).hexdigest()!='ca33c8e32bdd20f44afba6661ace3c19494327abee67ee42465d9dcfbccfa683':
        raise ValueError('06354 foreground integrity')
    size=(19*345+7)//8
    for i,(source,index,kind,label) in enumerate(META):
        lo,hi=(np.unpackbits(np.frombuffer(raw[(2*i+j)*size:(2*i+j+1)*size],np.uint8),count=19*345).reshape(19,345).astype(bool) for j in (0,1))
        if np.any(hi&~lo):raise ValueError('Threshold nesting')
        row=np.zeros((19,345,3),np.uint8)
        if kind=='adena':row[lo]=(194,194,0);row[hi]=(255,255,0)
        elif kind=='shot':row[lo]=(0,170,249);row[hi]=(0,170,255)
        else:row[lo]=(0,249,0);row[hi]=(0,255,0)
        yield source,index,kind,label,row,lo,hi

class Reviewed06354ForegroundTests(unittest.TestCase):
    def test_exact_masks_and_context_research_preserve_numeric_authority(self):
        counts=Counter()
        for source,index,kind,label,row,lo,hi in cases():
            if kind!='adena':continue
            for t,expected in zip((180,195),(lo,hi)):
                np.testing.assert_array_equal(colour_mask(row,kind,t),expected)
            strict,reason,tokens=reward_details(row,kind)
            alternate,why,other=reward_details(row,kind,alternate=True)
            self.assertEqual(tokens[3:4],other[3:4])
            for name,value in (('strict',strict),('alternate',alternate)):
                counts[name,status(value,(label,))]+=1
            print('06354 paired Adena',source,index,'strict',status(strict,(label,)),reason,'alternate',status(alternate,(label,)),why,'numeric',status(tokens[3][0],str(label)) if tokens else 'unavailable')
        self.assertEqual(sum(counts.values()),12)

    def test_exact_shot_and_item_masks_compare_candidates_without_training(self):
        counts=Counter()
        for source,index,kind,label,row,lo,hi in cases():
            if kind=='shot':
                for t,expected in zip((230,250),(lo,hi)):
                    np.testing.assert_array_equal(colour_mask(row,kind,t),expected)
                strict,reason,tokens=strict_shot_token_audit(row)
                pooled=candidate_details(row)
                expected='Use Soulshot: D Grade.'
                result=status(strict,expected)
                counts[kind]+=1
                print('06354 paired shot',source,index,result,reason,tuple(r for _,r in tokens),'pooled',status(None if pooled is None else pooled[1],expected))
            elif kind=='item':
                a,b=item_mask_reader(row,'item')()
                np.testing.assert_array_equal(a,lo);np.testing.assert_array_equal(b,hi)
                candidate=item_candidate(row,'item')
                self.assertIsNotNone(candidate)
                self.assertEqual(candidate[1][1],('You',label,1))
                strict=strict_item_candidate(row,'item',candidate)
                alternate,reason=personal_item_context_details(row)
                counts[kind]+=1
                print('06354 paired item',source,index,'strict',status(strict,candidate[0]),'alternate',status(alternate,('You',label,1)),reason)
        self.assertEqual(counts,{'shot':5,'item':3})

    def test_confirmed_numeric_results_and_boundary_disagreement_are_stable(self):
        from paired_reward_glyphs import word_boundary_audit,candidate_details
        expected={
            ('1529',1):(None,(248,),'layout_verified'),
            ('1529',3):((183,),(183,),'layout_verified'),
            ('1555',2):((83,),(83,),'layout_verified'),
            ('1555',3):((78,),(78,),'layout_verified'),
            ('1555',4):(None,None,'word_bounds'),
            ('1529',16):((77,),(77,),'layout_verified')}
        seen=set()
        for source,index,kind,label,row,_,_ in cases():
            if kind!='adena':continue
            key=(source,index);seen.add(key)
            strict,alternate,geometry=expected[key]
            self.assertEqual(candidate_details(row,kind)[0],strict)
            self.assertEqual(reward_details(row,kind,alternate=True)[0],alternate)
            audit=word_boundary_audit(row,kind)
            self.assertEqual(audit['status'],geometry)
            self.assertEqual(len(audit['positions']),5)
            changed=[p for p in audit['positions'] if p['start_delta'] or p['stop_delta']]
            self.assertEqual(bool(changed),geometry=='word_bounds')
            if changed:print('06354 boundary audit',source,index,changed)
        self.assertEqual(seen,set(expected))

    def test_boundary_audit_preserves_edge_veto_without_offsets(self):
        from paired_reward_glyphs import word_boundary_audit
        for _,_,kind,_,row,_,_ in cases():
            if kind!='adena':continue
            changed=row.copy();changed[0,4]=(255,255,0)
            self.assertEqual(word_boundary_audit(changed,kind),dict(status='edge_pixels',positions=[]))

    def test_confirmed_item_and_shot_comparisons_preserve_specific_blockers(self):
        expected_items={'Animal Bone':(('You','Animal Bone',1),'candidate'),
                        'Animal Skin':(None,'name_no_common_segmentation'),
                        'Necklace of Devotion Chain':(None,'name_no_common_segmentation')}
        expected_shots={2:('verified','no_common_segmentation','verified'),
                        4:('verified','verified','no_common_segmentation'),
                        5:('verified','no_common_segmentation','verified'),
                        6:('verified','no_common_segmentation','verified'),
                        9:('verified','verified','verified')}
        seen_items=set();seen_shots=set()
        for source,index,kind,label,row,_,_ in cases():
            if kind=='item':
                seen_items.add(label)
                self.assertEqual(personal_item_context_details(row),expected_items[label])
            elif kind=='shot':
                seen_shots.add(index)
                strict,reason,tokens=strict_shot_token_audit(row)
                self.assertEqual(tuple(why for _,why in tokens),expected_shots[index])
                self.assertEqual(strict,'Use Soulshot: D Grade.' if index==9 else None)
        self.assertEqual(seen_items,set(expected_items))
        self.assertEqual(seen_shots,set(expected_shots))

    def test_context_item_experiment_rejects_swapped_words_and_damaged_geometry(self):
        from shared_item import _aligned_item_layout
        for _,_,kind,_,row,_,_ in cases():
            if kind!='item':continue
            _,_,spans=_aligned_item_layout(row,'item')
            order=list(range(len(spans)));order[0],order[1]=order[1],order[0]
            chunks=[np.zeros((row.shape[0],4,3),row.dtype)]
            for i,j in enumerate(order):
                a,b=spans[j];chunks.append(row[:,a:b])
                if i+1<len(order):
                    gap=spans[i+1][0]-spans[i][1]
                    chunks.append(np.zeros((row.shape[0],gap,3),row.dtype))
            chunks.append(np.zeros((row.shape[0],4,3),row.dtype))
            swapped=np.concatenate(chunks,axis=1)
            edge=row.copy();edge[0,spans[0][0]]=(0,255,0)
            wrong=row.copy();wrong[:,:,0]=wrong[:,:,1]
            for bad in (swapped,edge,wrong,row[:,spans[0][0]:],np.zeros_like(row)):
                self.assertIsNone(personal_item_context_details(bad)[0])
