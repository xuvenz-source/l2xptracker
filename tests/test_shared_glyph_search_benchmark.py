"""Decision parity, including conflicts, across shared exact search paths."""
import io,tempfile,unittest,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
from glyph_core import pad_packed,unpack_mask,distinct_spellings
from chat_native import signature
from glyph_search_benchmark import reference_number,reference_words,reference_descenders,archive_rows
from xp_exact17 import number,digits
from item_glyphs import descender_index
from observed_glyph_pairs import build_pair_index


class SharedGlyphSearchTests(unittest.TestCase):
    def test_numeric_corpus_recombinations_and_mutations(self):
        checked=0
        for t in (235,245):
            table=digits(t)
            masks=[]
            for (shape,bits),labels in sorted(table.items()):
                h,w=map(int,shape.split('x'))
                masks.append(unpack_mask(bits.to_bytes((h*w+7)//8,'big'),h,w))
            for i,left in enumerate(masks):
                for right in masks:
                    for gap in (0,1,4,5):
                        body=np.concatenate((left,np.zeros((9,gap),bool),right),axis=1)
                        for grouped in (False,True):
                            self.assertEqual(number(body,table,group_text=grouped),
                                             reference_number(body,table,group_text=grouped))
                            checked+=1
                mutated=left.copy();mutated[4,0]=not mutated[4,0]
                for control in (mutated,left[:,::-1],np.pad(left,((0,0),(1,0)))):
                    self.assertEqual(number(control,table),reference_number(control,table))
                    checked+=1
            # An exact signature may have two labels; never choose one.
            conflict={k:set(v) for k,v in table.items()}
            sig=signature(masks[0]);conflict[sig]={'1','2'}
            self.assertIsNone(number(masks[0],conflict))
        self.assertGreater(checked,6000)

    def test_generic_numeric_table_retains_vertical_signature_semantics(self):
        body=np.zeros((9,2),bool);body[1:8,:]=True
        table={signature(body):{'1'},('9x0',0):{'2'}}
        self.assertEqual(number(body,table),1)
        self.assertEqual(number(body,table),reference_number(body,table))
        zero=np.ones((9,1),bool)
        self.assertEqual(number(zero,{signature(zero):{'0'}},group_text=True),'0')
        pair=np.concatenate((zero,np.zeros((9,1),bool),zero),axis=1)
        self.assertIsNone(number(pair,{signature(zero):{'0'}}))
        self.assertEqual(number(pair,{signature(zero):{'0'}},group_text=True),'00')

    def test_word_ambiguity_semantics_and_iteration_order(self):
        g=np.ones((9,1),bool)
        body=np.concatenate((g,np.zeros((9,1),bool),g),axis=1)
        for joined in ('ll','U'):
            a=np.packbits(g).tobytes();b=np.packbits(body).tobytes()
            for index in ({1:{a:{'l'}},3:{b:{joined}}},{3:{b:{joined}},1:{a:{'l'}}}):
                for ordered in (False,True):
                    self.assertEqual(distinct_spellings(body,index,ordered_widths=ordered),
                                     reference_words(body,index,ordered_widths=ordered))

    def test_packed_padding_matches_unpack_pad_repack(self):
        rng=np.random.default_rng(6358)
        for h in (8,9,10,12):
            for w in range(1,17):
                for target in (h,12):
                    body=rng.random((h,w))<.4
                    raw=np.packbits(body).tobytes()
                    if h*w%8:raw=raw[:-1]+bytes([raw[-1]|((1<<(8-h*w%8))-1)])
                    self.assertEqual(pad_packed(raw,h,w,target),
                        np.packbits(np.pad(body,((0,target-h),(0,0)))).tobytes())
        with self.assertRaises(ValueError):pad_packed(b'',9,1,12)
        # The permissive legacy normalizer must not weaken pair validation.
        with self.assertRaises(ValueError):build_pair_index([('l',9,1,'ff81','ff80')],12,allow_baseline_padding=True)

    def test_descender_indexes_are_exactly_unchanged(self):
        for t in (230,250):
            self.assertEqual(descender_index(t),reference_descenders(t))

    def test_benchmark_archive_is_bounded_and_only_loads_raw_rows(self):
        png=io.BytesIO();Image.new('RGB',(345,17)).save(png,format='PNG')
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'bundle.zip'
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('row-01/raw.png',png.getvalue())
                z.writestr('row-01/ocr-01.png',b'ignored')
            rows,digest=archive_rows(path)
            self.assertEqual(len(rows),1);self.assertEqual(rows[0].shape,(17,345,3))
            self.assertEqual(len(digest),64)
            with zipfile.ZipFile(path,'w') as z:z.writestr('row-01/raw.png',b'x'*(4*1024*1024+1))
            with self.assertRaisesRegex(ValueError,'Oversized PNG'):archive_rows(path)


if __name__=='__main__':unittest.main()
