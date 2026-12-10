"""Exact word hashes derived independently from original diagnostic pixels."""
import hashlib,unittest
import numpy as np
from glyph_core import unpack_mask
from item_glyph_data_1149_variety import RECORDS
from native_item_composition import observations,name_indexes,decode_name

WORDS=(
    (17,3,35,"319d1ce2e445251888b9e7e3bef7e402a0131d8f0f4c6ead5976d9f75d5ed9e3","aa4b5f85c64b873977f8713aa986b7db3a3791527a2a90d965bfdb3714b4fb77"),
    (17,4,40,"02d0971ef0f41de5a88c2aab8798538a6142c7c169f78e28e45c9974922e31e5","531f4486290cfadd62a5ffc2a571790b374fa1e144f19eedf95d2db22defd854"),
    (17,5,35,"9979298fef1b46ad56ef76167a6f85688ceb2210e66d038efb2d2926c6bd76b5","36340d740da7e24f59a3a256a61c46a4a1d3a61a014707d7c6804a2aa50e9e7a"),
    (20,3,41,"699485424466bbcb90c3efde3305b45454d12d2fddafe906ca5690cfaf513ffe","c0f1afc8241de2e9bdf07b5921c60f60ea1ecbdadd2aafa1c7287a79a2fe9ddb"),
    (22,3,32,"0268d0a02cafbd43e41aa7493dce8c8fe9d6301e3e83d3064a74fa484f187891","bdac4835386524b8fb0afc361947463e7a7b012cdd8d82397d2345f982a60bde"),
    (22,4,21,"2af8b6e0969c5840b1dd4fbd28bd65f888e8305be15413fe2300c25a46e74d2f","430437bcfaed44fe6257fe970862254f19d69462a7e9a6e7a1a9d6de14029a6b"),
    (24,3,41,"9a1f87af8e7431022f4be9fc19f6c077f30d78cde233e82973f4f14198f21089","7efc2794786ebc20111e8cb803cbb11767af13c12a5d0c19e2abdcfad6044c59"),
    (24,4,37,"f314a04633df283cb215b3e4dc31c61805510fb33058dca3b0dc27a07a1903dd","1cdb156ff87e2d3f8cde16fc786be0110dfec21a261aaf155d28b04b9e54aa86"),
    (24,5,34,"dc3efc9be33650c5158f9dfe70bb7e9a97a08353ac590a55213237e248db928f","396ee9da5257bfad0a351a5fe36a88ee0602c607a6781109482806d8ca1544db"),
)
# These two spans are fixture-only, never training.
EXCLUDED={
    (22,4):('ox',7,19,'0000007b3c9284c84c84cc927b2000000000','000000712c9284c84c84cc92712000000000'),
    (24,4):('ov',12,24,'00000032189085285284808c300000000000','00000032000085284084000c300000000000'),
}
RESERVED=(
    (21,'Suede.',12,36,'3800004008000004008110c3c308110204083912244880d13e44f805120448001120448170d0e3439000000000000000000000000000','3800004008000004008110c1c308110204083112044800513e44f805120448001100440170d0e3431000000000000000000000000000','79ff0ef5e875024f0184e6d46cd5bbbbc1ebece3759154388ffa26e73b3d5281','2171f1898fff599c5ceddb0bc8477f30f0b32e5dceb691e0f1da49b0b43de6d1'),
    (23,'Coal.',9,26,'38000210000088030e22002048808412202124880851210024493830d240','38000210000088030e22000048808412202124880851210004493830d240','4803046e52aa4558d77ced734716704b5509e6e5c10f0916e2e310933951b159','14dd89ff44bb9e6dbc9f790f1af406020b0a4cba2deddfe199111795cc335706'),
)

class VarietyTests(unittest.TestCase):
    def test_all_nine_words_reconstruct_to_original_source_hash(self):
        self.assertEqual(len(RECORDS),51)
        for source,word,width,*digests in WORDS:
            groups=[r for r in RECORDS if r[0]==source and r[3]==word]
            name=groups[0][2];expected=(name+'.').split()[word-3]
            parts=[r[4:] for r in groups]
            if (source,word) in EXCLUDED:
                label,x,y,l,r=EXCLUDED[source,word]
                parts.append((label,x,y,12,l,r))
            parts.sort(key=lambda r:r[1])
            self.assertEqual(''.join(r[0] for r in parts),expected)
            masks=[np.zeros((12,width),bool) for _ in range(2)]
            occupied=np.zeros(width,bool)
            for label,x,y,h,l,r in parts:
                self.assertFalse(occupied[x:y].any());occupied[x:y]=True
                for m,bits in zip(masks,(l,r)):
                    m[:h,x:y]=unpack_mask(bytes.fromhex(bits),h,y-x)
            self.assertEqual([hashlib.sha256(np.packbits(m).tobytes()).hexdigest() for m in masks],digests)
            self.assertFalse(np.any(masks[1]&~masks[0]))
            for veto in (False,True):
                value,why=decode_name(*masks,groups[0][1],name_indexes(groups[0][1],12,name,veto))
                self.assertIn(value,(None,expected))
                print('1149 held identity word',source,expected,veto,value,why)

    def test_reserved_words_never_enter_training(self):
        for source,expected,h,w,l,r,dl,dr in RESERVED:
            self.assertFalse(any(s=='1149/row-%02d'%source for s,_,_ in observations('item')))
            self.assertEqual(hashlib.sha256(bytes.fromhex(l)).hexdigest(),dl)
            self.assertEqual(hashlib.sha256(bytes.fromhex(r)).hexdigest(),dr)
            masks=[unpack_mask(bytes.fromhex(bits),h,w) for bits in (l,r)]
            for veto in (False,True):
                value,why=decode_name(*masks,'item',name_indexes('item',h,expected.rstrip('.'),veto))
                self.assertIn(value,(None,expected))
                print('1149 reserved unseen word',source,expected,veto,value,why)
