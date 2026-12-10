"""Retained native foregrounds and identity-held-out name composition."""
import base64,zlib,unittest,hashlib
from unittest.mock import patch
import numpy as np
from glyph_core import unpack_mask
from shared_item import _item_layout_details
from verified_rewards_06330 import recognise
from item_glyph_data_1053 import RECORDS
from native_item_composition import observations,compile_groups,name_indexes,decode_name,inspect,evaluate
from test_reviewed_1053 import row as green_row
from test_reviewed_06354_foregrounds import cases
from test_06358_0728_rewards import FIXTURES,fixture

YELLOW={
    2:("eJxrY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFz5x2PBEneHh8YiCD0ru/XItXGkFHBueVCZZiKR0CDJ5TjBi6ZhpxOI5W82T0WUmo6DCTCWHRo5AJoWTSiyOE4VUHD4qOnUquCQpKKkIqXgYKHIpuJxUP/BzklJNh+ASjUAV/p4aFpcil04jFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jIbhZQlmFlOdDYpuM00cklI9GwQFNAUUpkpUPFBySbxgU2loJwN/8THx3s4LOexK1XKufTDfAoDjFDagQEDQJVKYMrwQCg+IAYASco+gQ==","eJxrYmBQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFY84bHiizvDwaETBByX3PrkWrpQCjg1PKpMsRFI6BJk8BYxYOmYqsXBOVvFkdJnIKKgwU8mhkSOQScFTicVxopCKw0dFp04FlyQFJRUhFQ8DRS4Fl5PqB35OUqrpEFiiEajC31PD4lLk0mnEoujCMVGiQUDJxUOQSaSVS5lRsIOho9FjoopDm0ejkLIEM4tHJ5OC20wjlwRHzwZBAU0hlU6BggtKJokPbDIF5Wz4Jz5u7+HQnMeuVCnn0gvzKQwwQmkHBgwAVSqBKcMDofiAGACRQzqS"),
    4:("eJxrY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFz5x+PBEneHx0YqCD0ru/XItXGkFHBueVCZZiKR1CDJ5TjBi6ZhpxHJyspono8tMRkGFmUoOzRyBTAonlVgcJwqpOHxUdOpUcElSUFIRUvEwUORScHmpfuDnJKWaDsElGoEq/D01LC5FLp1GLIouHBMlGgSUXDwEmURauZQZBTsYOho9Jqo4tGU2CiVLMLOc6GxScJtp5JKQ6NkgKKAppDJToOKDkk3iA5tKQTkb/omPj/dwWM5jV6qUc+mH+RQGGKG0AwMGgCqVwJThgVB8QAwATp0/vQ==","eJxrY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFz5x2PBEneHh0YiCD0rufHItXCkFHBueVCZZiKR0CDJ5TjBi6ZhpxOI5WcWT0WUmo6DCRCWHRo5AJoWTSiyOE4VUHD4qOnUquCQpKKkIqXgIKHIpuJxUP/BzklJNh+ASjUAV/p4aFpcil04jFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jwahZQlmFlOdDIpuM00cklw9GwQFNAUUukUqLigZJL4wKZSUM6Gf+Lj9h4OzXnsSpVyLr0wn8IAI5R2YMAAUKUcmDI8EIoPiAEPOjxv"),
    6:("eJxrY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFx5x2PBEneHh0YiCD0ru/XItXCkFHBueVCZZiKR0CDJ5TjBi6ZhpxOI5WS2S0WUmo6DCTCWHRo5AJoWTSiyOE4VUHD4qOnUquCQpKKkIqXgYKHIpuJxUP/BzklJNh+ASjUAV/p4aFpcil04jFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jwahZQlmFk8OpsU3GYauyQ4ejYICmgKqXQKFFxQMkl8YJMpKGfDP/Hx8R4OSzl2pUo5l16YT2GAEUo7MGAAqFIJTBkeCMUHxACCmDzT","eJxrYmBQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFY84bHiizvDwaETBByV3PrkWLpUCjg1PKpMsRFI6BJk8BZRYOmYqsXBOVvNkdJnIKKgwUcmhkSOQScFTicVhopCKw0dFp04FliQFJRUhFQ8BRS4Fl5PqB35OUqrpEFiiEajC31PD4lLk0mnEoujCMVGiQUDJxUOQSaSVS5lRsIOho9FjoopDm0ejkLIAE4tHJ5OC20wjlwRGTwZBAU0hlU6BggtKJokPbDIF5Wz4Jx5u7+FQlGNXqpRz6YX5FAYYobQDAwZAV4oA0EDhA2IA5BE3yg=="),
    7:("eJxrY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFx5x2PBEneHh0YiCD0rufHItXCkFHBueVCZZiKR0CDJ5TjBi6ZhpxOI5Wc2T0WUmo6DCTCWHRo5AJoWTSiyOE4VUHD4qOnUquCQpKKkIqXgYKHIpuJxUP/BzklJNh8ASjUAV/p4aFpcil04jFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jwbhZQlmFk8OpsU3GYauSQwejYICmgKqXQKFFxQMkl8YJMpKGfDP/Hx8R4Oy3nsSpVyLr0wn8IAI5R2YMAAUKUSmDLQQOEDYgAEhjx5","eJxrYmBQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAwYGBwAPEYFY84bHiizvDwaETBByV3PrkWLpUCjg1PKpMsRFI6BJk8BZRYOiYqsXBOVvFkdJnIKKgwUcmhkSOQScFTicVhopCKw0dFp04FliQFJRUhFQ8BRS4Fl5PqB35OUqrpEFiiEajC31PD4lLk0mnEoujCMVGiQUDJxUOQSaSVS5lRsIOho9FjoopDm0ejkLIAE4tHJ5OC20wjlwRGTwZBAU0hlU6BggtKJokPbDIF5Uz4BQ+39XAoyrErVcq59MJ8CgOMUNqBAQOgK8UAfEAMAGT0NvM="),
    8:("eJxrY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFx5x2PBEneHh0YiCD0ru/XItXGkFHB+eVCZZiKR0CDJ5TjBi6ZhpxOI52cyT0WUmo6DCTCWHRo5AJoWTSiyOE4VUHD4qOnUquCQpKKkIqXgYKHIpuJxUP/BzklJNh+ASjUAV/p4aFpcil04rFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jIbhZQlmFlOdDYpuM3c5JLg6NkgKKAppNIpUPFBySbxgU2loJwN/8THx3s4LOexK1XKufTDfAoDjFDagQEDQJVKYMrwQCg+IAYAlYo+/w==","eJxrYmBQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFx5x2PBEneHh0YiCD0rufHItXCkFHBueVCZZiKR0CDJ5TjBi6ZioxMI5Wc2T0WUio6DCTCWHRo5AJoWTSiyOE4VUHD4qOnUqsCQpKKkIqXgYKHIpuJxUP/BzklJNh+ASjUAV/p4aFpcil04rFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jwbhZQlmFk8OpsU3GYauSQwejYICmgKqXQKVHxQMkl8YJMpKGfDP/Fxew+Hphy7UqWcSy/MpzDACKUdGDAAVKkEpgw0UPiAGABDIzst"),
}
def yellow_row(i):
    lo,hi=(unpack_mask(zlib.decompress(base64.b64decode(v,validate=True)),12,211) for v in YELLOW[i])
    expected={
        2:('605cddb5dd8e45fd18b8b1b1fd401bca0f5145d6eb9b5b61effb756c04204a90','fb064767b538850c6ea4aed5916f5a3c9a4fdc446366a15f4f3122a001d359d0'),
        4:('5022296d148159800ee62224fe27092ff88c68c9b9037d1ca1765f7429786061','ca17f3ddd980f88bb3eef6de7f6b65c897ebc60ff8bc9b93cb012ecf4c2bfd7a'),
        6:('e1ac82592eeafc3727e8874596139a83106ac7092be22bd133e43e94460d0588','f8ac3ea77d2229f173053876bad02600e70303e452b5cc3809d8cd0a125f2372'),
        7:('987af53a92fa9dd945cdd535943937698d8e9df0d06cb85e171b9e5a412a8e4c','68aaa7d5d076fdcc768308b53ac071f1b1529889759b2567b242c685b14417a0'),
        8:('76081eb16dbd41987b3f761cc8876a680fca6d978d4df7b3bfc1a54cea72a3a8','ca024e5a885cd3812f3be0d30e6da8ab8e4d327c374da4818d8b4c0586b1c7e9'),
    }[i]
    if tuple(hashlib.sha256(np.packbits(m).tobytes()).hexdigest() for m in (lo,hi))!=expected:
        raise ValueError('1053 retained foreground integrity')
    row=np.zeros((18,345,3),np.uint8);y=4 if i==8 else 5
    view=row[y:y+12,23:234];view[lo]=(185,185,0);view[hi]=(255,255,0)
    return row

def join_word(text):
    # Recombine observed individual pixels, not an independent capture.
    groups={r[0]:r for _,_,r in observations('item') if len(r[0])==1}
    pairs=[]
    for c in text:
        _,h,w,lo,hi=groups[c]
        pairs.append(tuple(unpack_mask(bytes.fromhex(bits),h,w) for bits in (lo,hi)))
    return tuple(np.concatenate([part for i,p in enumerate(pairs) for part in
                      ([np.zeros((9,2),bool),p[k]] if i else [p[k]])],axis=1) for k in (0,1))

class CompositionalItemTests(unittest.TestCase):
    def test_latest_intervals_and_all_six_live_witness_fixtures(self):
        for source,p,name,word,label,x,y,h,l,r in RECORDS:
            row=green_row(source) if p=='item' else yellow_row(source)
            layout,reason=_item_layout_details(row,p)
            self.assertIsNotNone(layout,reason)
            low,high,spans=layout;a,b=spans[word]
            self.assertIn(label,(name+'.').split()[word-3])
            self.assertLessEqual(y,b-a)
            self.assertTrue(x==0 or not low[:,a+x-1].any())
            self.assertTrue(y==b-a or not low[:,a+y].any())
            for m,bits in zip((low,high),(l,r)):
                self.assertTrue(m[:,a+x].any() and m[:,a+y-1].any())
                self.assertFalse(m[h:,a+x:a+y].any())
                self.assertEqual(np.packbits(m[:h,a+x:a+y]).tobytes().hex(),bits)
        self.assertEqual(len(RECORDS),67)
        for i in (2,4,6):
            layout,_=_item_layout_details(yellow_row(i),'adena')
            low,high,spans=layout
            for word in (3,4,5):
                a,b=spans[word];covered=np.zeros(b-a,bool)
                groups=sorted((x,y,label) for source,_,_,j,label,x,y,*_ in RECORDS if source==i and j==word)
                self.assertEqual(''.join(label for _,_,label in groups),('Bloody','Axe','Insignia.')[word-3])
                for x,y,_ in groups:
                    self.assertFalse(covered[x:y].any());covered[x:y]=True
                self.assertFalse(low[:,a:b][:,~covered].any())
                self.assertFalse(high[:,a:b][:,~covered].any())
            self.assertEqual(recognise(yellow_row(i),'adena'),'You have earned Bloody Axe Insignia.')
        for i in (7,8):
            self.assertIsNone(recognise(yellow_row(i),'adena'))

    def test_recombined_unseen_word_has_no_full_word_template(self):
        lo,hi=join_word('Vine.')
        idx=name_indexes('item',9,None,False)
        self.assertEqual(decode_name(lo,hi,'item',idx),('Vine.','verified'))
        self.assertTrue(all(len(label)<=2 for bucket in idx[2].values() for labels in bucket.values() for label in labels))
        # A clipped or invented group cannot be rescued by an item name.
        hi=hi.copy();hi[0,0]=not hi[0,0]
        self.assertIsNone(decode_name(lo,hi,'item',idx)[0])
        with self.assertRaises(ValueError):compile_groups([('Vine',9,1,'ff80','ff80')],9)

    def test_all_sources_of_held_item_removed_and_real_rows_scored(self):
        full=name_indexes('item',9,None,False)[2]
        held=name_indexes('item',9,'Varnish',False)[2]
        self.assertGreater(sum(map(len,full.values())),sum(map(len,held.values())))
        self.assertFalse(any('V' in labels for b in held.values() for labels in b.values()))
        self.assertFalse(name_indexes('adena',12,'Bloody Axe Insignia',False)[2])
        retained=[('1053/01','item','Iron Ore',green_row(1)),('1053/03','item','Varnish',green_row(3))]
        retained.extend((source+'/%d'%i,kind,label,row) for source,i,kind,label,row,_,_ in cases() if kind=='item')
        retained.extend(('1053/%02d'%i,'adena','Bloody Axe Insignia',yellow_row(i)) for i in (7,8))
        results=evaluate(retained)
        self.assertEqual(len(results),7)
        for r in results:
            for mode,result in r['modes'].items():
                self.assertNotEqual(result['outcome'],'wrong',r)
                self.assertNotIn('wrong',result['word_outcomes'],r)
            print('identity-held-out native item',r)

    def test_name_only_path_cannot_authorize_context_or_currency(self):
        rgb=green_row(1)
        provider=lambda h:name_indexes('item',h,None,False)
        with patch('native_item_composition.contextual_details',side_effect=[('You','strict'),('have','strict'),('obtained','strict')]):
            r=inspect(rgb,'item',provider)
            self.assertEqual(r['candidate'],('You','Iron Ore',1))
        with patch('native_item_composition.contextual_details',side_effect=[('Other','strict'),('has','strict'),('obtained','strict')]):
            self.assertIsNone(inspect(rgb,'item',provider)['candidate'])
        self.assertIsNone(inspect(rgb[5:],'item',provider)['candidate'])
        self.assertIsNone(inspect(rgb,'adena',provider)['candidate'])
