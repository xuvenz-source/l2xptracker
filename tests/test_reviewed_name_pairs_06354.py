"""Historical green paired observations verified against original retained masks."""
import unittest
from item_glyph_data_06354 import RECORDS
from native_item_composition import observations,compile_groups,inspect,name_indexes,decode_name
from immutable_glyph_index import frozen_index
from paired_glyphs import THRESHOLDS,profile_index
from reviewed_character_overlay import reviewed_intervals
from shared_item import _item_layout_details
from test_reviewed_06354_foregrounds import cases
from test_reviewed_character_overlay import SKIN,NECKLACE,DEVOTION,CHAIN
from test_item_variety_1149 import RESERVED


class ReviewedName06354Tests(unittest.TestCase):
    def test_all_paired_records_equal_reviewed_intervals(self):
        actual=[]
        for source,i,p,name,row,*_ in cases():
            if p!='item' or name=='Animal Bone':continue
            lo,hi,spans=_item_layout_details(row,p)[0]
            ann={4:SKIN} if name=='Animal Skin' else {3:NECKLACE,5:DEVOTION,6:CHAIN}
            words=('You have obtained '+name+'.').split()
            for word,intervals in sorted(ann.items()):
                a,b=spans[word]
                values,why=reviewed_intervals(lo[:,a:b],hi[:,a:b],words[word],intervals)
                self.assertEqual(why,'reviewed')
                for (position,x,y),(label,width,l,r) in zip(intervals,values):
                    self.assertEqual(width,y-x)
                    actual.append(('%s/row-%02d'%(source,i),name,word,label,x,y,lo.shape[0],l.hex(),r.hex()))
        self.assertEqual(tuple(actual),RECORDS)
        self.assertEqual(len(actual),22)
        self.assertFalse(any(s=='06354/1529/row-07' for s,_,_ in observations('item')))
        self.assertFalse(any(s.startswith('06354/') for s,_,_ in observations('adena')))

    def test_incremental_and_held_identity_replay(self):
        def provider(h,exclude=None,previous=False,veto=True):
            records=[r for s,n,r in observations('item')
                     if (not previous or not s.startswith('06354/'))
                     and (exclude is None or n.casefold()!=exclude.casefold())]
            a,b,pairs=compile_groups(records,h)
            if not veto:return a,b,pairs
            t1,t2=THRESHOLDS['item']
            return (frozen_index(profile_index('item',t1,h),a,preserve_existing=False),
                    frozen_index(profile_index('item',t2,h),b,preserve_existing=False),pairs)
        for h in (9,12):
            old=provider(h,previous=True,veto=False)[2]
            new=provider(h,veto=False)[2]
            print('06354 staged green inventory',h,sum(map(len,old.values())),sum(map(len,new.values())))
            self.assertGreaterEqual(sum(map(len,new.values())),sum(map(len,old.values())))
        for source,i,p,name,row,*_ in cases():
            if p!='item':continue
            expected=('You',name,1)
            for veto in (False,True):
                old=inspect(row,p,lambda h:provider(h,previous=True,veto=veto))
                new=inspect(row,p,lambda h:name_indexes(p,h,None,veto))
                held=inspect(row,p,lambda h:name_indexes(p,h,name,veto))
                for result in (old,new,held):
                    self.assertIn(result['candidate'],(None,expected))
                if old['candidate'] is not None:self.assertEqual(new['candidate'],old['candidate'])
                print('06354 paired name replay',name,veto,old['candidate'],new['candidate'],held['candidate'])
        # The latest reserved words remain separate from this training.
        from glyph_core import unpack_mask
        import hashlib
        for source,expected,h,w,l,r,dl,dr in RESERVED:
            self.assertEqual(hashlib.sha256(bytes.fromhex(l)).hexdigest(),dl)
            self.assertEqual(hashlib.sha256(bytes.fromhex(r)).hexdigest(),dr)
            lo,hi=(unpack_mask(bytes.fromhex(v),h,w) for v in (l,r))
            old=decode_name(lo,hi,'item',provider(h,previous=True))
            new=decode_name(lo,hi,'item',name_indexes('item',h,None,True))
            self.assertIn(old[0],(None,expected))
            self.assertIn(new[0],(None,expected))
            if old[0] is not None:self.assertEqual(new[0],old[0])
            print('06354 additional reserved word replay',expected,old,new)
