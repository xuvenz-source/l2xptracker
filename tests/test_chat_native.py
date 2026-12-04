"""Held-out screenshot masks, not used to construct the template library."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_native import recognise,THRESHOLDS
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS

DATA='eNrtWclu3EYQ/ZVgznOoqm6R1f+QnHIUfGB6mkkA2TGSGMjn571qksORvEiwpEh2OBCXZrF6e682XV8ffpz+/LUdjoe/fvvjb1wOx+s3x2v1o4725niQJzlMPK5a48yG5ahxl/pr34ma7UV9E+3nC9Est0Wn7e4sOsoYok2lSLOGm1kpikHhmr3JACGIFnF3iKpC1CQlXB0ibhgUroOo8whRhWBy3kHUFB2xv2JZQ6vwBS4hOmP67ROiDWrwAiJo58CwKiGqbRP1KUQti1NrTEtLTD5E8cUdUZVNVPaiehYdckxuE8W8McEs2XhXLPHaV2DgtlSIqheIZMEyyuiSKq61aDVlQ4hysxPUVMe6epZXdBxeARHyIxFh+BwR5III9phEGD5NBL1FBP0PiSA7ItgXiJA+SgTbEyG9MiLANxx+aqffP7wFJ/55jxOW9gc1uA3cHNXoPIaj2fBkzuPLR75X277FV1Ltj441bGGKLc7z1oxtA2Vh51Q/16ErttrMbG1pQuxp4D8BZAqj6Bm0qVpT9WI+SPSSg3jAxqjRQtbloPhEhQKAFY0uiFvL/b0F6YRYA8DXFv6cf1CoHfkSVMnoEM8xBQ8rQdgXZYvzE+KYYI8Os9vYJBcSFB2OjcglGdAhUK7o0Nkh16I02TokS2i1Ljo06aYF/fnaYR8Vl6bP0J1Gkdakz5Cd6faeGnuHfU/4SzBUYOSksGg41zEPMCijnkC3sWG7hGqGomypYwsWfmzv9DGRd59DX6f7em4q6ldTUW5RUfZUlE5FX6l4ukPF0yUVZaOiPDcV646K1bsloMieivJiqOipU1HuUFG+MyrSgf78drq5ASmnU3s34YoFg//Emc7zCplXejrnCVjLLswMuuXexL1y0S0+tFtMzLotEXarVEatyypjixsQ+guiNUOoOKdTG9XAVux0DoxAIDnei1wxcgra2IAgqCRsfNHEh4inKJDImWDKlXIcNT4xn2TIRCkHG0nZ8lQJSSPG8WWZoSizm5znEvYC2lKLp2TBI6ovTGugaMKHJVixDJZMifdYA2gZOgOwcJUqOVgO30gWxWhTDIPL5+jZAHUFnuusZcJ3szIjGsFLsNZnvnd5VcfTuY9u6x8djIiwd2Bs9gAwaoCRBm0Do94GY97AaBdglOUpPyUYF3Ocz2C0DYwcrW1ghGXdwOjfDhgvMpCtaPXuw81NZB56JU+YefgOrBeepiOZmXTg2TtUe2beVuQueXneqcJ9ilbfqUqeIp3G1hOmA+IRpuOMLAzZ+Cy1J+MBNWKgxyEWaW/nDJ2pM3el4kEZSmzJMXAD8dF6qsuPWprp8enGm/FKvhUqQ6gB1z4TL+GxI/HmbVeFbBoP0LOo0pWhDFJ0HZX2oM0jSiBf+cOyIJ7CBB0uqXKsmCByejkhOm/5ezOFLwNapxVaXX6BlnRoyRla8gBotc9Dy+8HLflaaLHSepIXDC0atrUYv0WGuWy2zY+m6XmrKlXPlcKtYnnGmfXkCchUP7vmy+rjlqft7lknrDXQuzaru1zGAh1q53vkETUnuLid5lyjsKYjIk5B8IX9v6ojssEy0s0xKtSJ4zFPDbYFf5DJmpiGYQRInJDZ2JASR5VrzQOiPaAuiis2QFBL8UCPUjqYkAcn8ko4bEJabUnZECNGbVRyz2aMNKEsxmfjzJyQidyI3CvNZUkFaXuB1DwjXNHI1nKPLAvT0E41wL3l4EWkemOUhPgBPX8q3UpQIalwFakZmYPh4tkjW42MrUY7A5YSCeM6qQyyVFkmZZzUsCaHvhRpS1ceXqcOfJ2SVPzhTfUB62RcrOK9vEtgDBWCUDVE7lth1zFf1o1ip0ZnhQbjwE4xIpJecE5pYmVXTyrf5nF4mRSWB1HYWJJ4FArnPYXbJYVZPpcw9qSwNogGhTVH4X2lsDPQtQdROHcKy10K2/dB4XxBYf7XZqGw/0/he/jqN/8CpSVVDQ=='

def samples():
    for size,kind,text,expected,shape,lo,hi in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((*shape,3),np.uint8)
        for threshold,bits in zip(THRESHOLDS[kind],(lo,hi)):
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=shape[0]*shape[1]).reshape(shape).astype(bool)
            # Bright core pixels must also pass the configured colour gate.
            # 255 is a valid representative for the upper-threshold mask.
            intensity=255 if threshold==THRESHOLDS[kind][-1] else threshold
            row[mask]=(intensity,0,intensity) if kind=='xp' else (intensity,intensity,0) if kind=='adena' else (0,170,intensity)
        yield size,kind,text,None if expected is None else tuple(expected),row

class ChatNativeTests(unittest.TestCase):
    def test_held_out_pixels(self):
        for size,kind,text,expected,row in samples():
            with self.subTest(size=size,kind=kind,text=text):
                self.assertEqual(recognise(row,kind),expected)
    def test_clipped_blank_and_wrong_colour(self):
        for _,kind,_,expected,row in samples():
            if expected is not None:
                self.assertIsNone(recognise(np.zeros_like(row),kind))
                self.assertIsNone(recognise(row[:,4:],kind))
                self.assertIsNone(recognise(row,'shot' if kind!='shot' else 'xp'))
    def test_pipeline_enabled_and_disabled(self):
        for _,kind,text,expected,row in samples():
            if expected is None:continue
            line='Use Soulshot: No Grade.' if kind=='shot' else ('You have obtained '+text+' Adena.' if kind=='adena' else f'You have acquired {expected[0]} XP and {expected[1]} SP.')
            with patch('tracker.recognise_numeric',return_value=None),patch('tracker.single_ocr',side_effect=AssertionError('native match should bypass OCR')):
                result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                # Small and native readers may canonicalise the verb differently.
                from tracker import parse
                self.assertEqual(parse(result[0][1]),parse(line))
            with patch('tracker.recognise_native_chat',side_effect=AssertionError('disabled')),patch('tracker.single_ocr',return_value=line):
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS)),[('line',line)])
    def test_unmatched_falls_back(self):
        for _,kind,text,expected,row in samples():
            if expected is not None:continue
            line='Use Soulshot: No Grade.' if kind=='shot' else 'You have obtained '+text+' Adena.'
            with patch('tracker.recognise_numeric',return_value=None),patch('tracker.single_ocr',return_value=line) as ocr:
                self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('line',line)])
                self.assertGreaterEqual(ocr.call_count,2)

    def test_lazy_threshold_search_matches_original_captured_and_negative_rows(self):
        from chat_native import colour_mask,recognise_mask,HEIGHT
        def original(row,kind,generated=None):
            masks=[colour_mask(row,kind,t) for t in THRESHOLDS[kind]]
            results=[]
            for size in HEIGHT:
                reads=[recognise_mask(m,size,kind,t) if generated is None else recognise_mask(m,size,kind,t,generated.get(size)) for m,t in zip(masks,THRESHOLDS[kind])]
                if reads[0] is not None and reads[0]==reads[1]:results.append(reads[0])
            return results[0] if len(results)==1 else None
        for _,kind,_,_,row in samples():
            damaged=row.copy();damaged[0,0]=(255,0,255) if kind=='xp' else (255,255,0) if kind=='adena' else (0,170,255)
            for sample in (row,row[:,::-1],row[:,4:],damaged,np.zeros_like(row)):
                for generated in (None,{}):
                    self.assertEqual(recognise(sample,kind,generated),original(sample,kind,generated))

    def test_no_second_threshold_without_first_candidate(self):
        from chat_native import colour_mask,HEIGHT
        row=np.zeros((17,345,3),np.uint8)
        with patch('chat_native.colour_mask',wraps=colour_mask) as mask,patch('chat_native.recognise_mask',return_value=None) as read:
            self.assertIsNone(recognise(row,'xp'))
            mask.assert_called_once_with(row,'xp',THRESHOLDS['xp'][0])
            self.assertEqual(read.call_count,len(HEIGHT))

    def test_second_verified_size_remains_ambiguous_even_with_same_value(self):
        from chat_native import colour_mask,HEIGHT
        row=np.zeros((17,345,3),np.uint8)
        self.assertGreaterEqual(len(HEIGHT),2)
        with patch('chat_native.colour_mask',wraps=colour_mask) as mask,patch('chat_native.recognise_mask',return_value=(10,1)) as read:
            self.assertIsNone(recognise(row,'xp'))
            self.assertEqual(mask.call_count,2)
            self.assertEqual(read.call_count,4)

    def test_exact_reverse_digit_index_matches_all_calibrated_profiles(self):
        from chat_native import library,digit_choices,matches
        for profile,lib in library().items():
            index=digit_choices(lib)
            signatures={sig for d in '0123456789' for sig in lib.get('d:'+d,())}
            for sig in signatures|{None,('1x1',0),('9x9',1234567)}:
                expected=tuple(d for d in '0123456789' if matches(sig,lib.get('d:'+d,())))
                self.assertEqual(index.get(sig,()),expected,profile)

    def test_reverse_digit_index_preserves_conflicts_and_is_content_keyed(self):
        from chat_native import digit_choices,_digit_index,digit_cache_summary
        _digit_index.cache_clear()
        self.addCleanup(_digit_index.cache_clear)
        shape=('8x5',123)
        lib={'d:1':(shape,shape),'d:7':(shape,)}
        first=digit_choices(lib)
        self.assertEqual(first[shape],('1','7'))
        self.assertIs(first,digit_choices(dict(lib)))
        self.assertEqual(digit_cache_summary()['hits'],1)
        lib['d:7']=()
        self.assertEqual(digit_choices(lib)[shape],('1',))
        self.assertEqual(first[shape],('1','7'))
        for i in range(40):digit_choices({'d:0':(('8x5',i),)})
        self.assertEqual(digit_cache_summary()['entries'],32)

    def test_generated_candidate_never_overrides_conflicting_verified_digits(self):
        from chat_native import recognise_mask,colour_mask,signature,parts,library
        for size,kind,text,expected,row in samples():
            if expected is None or kind!='adena':continue
            threshold=THRESHOLDS[kind][0]
            body=colour_mask(row,kind,threshold)
            if recognise_mask(body,size,kind,threshold) is None:continue
            ys=np.flatnonzero(body.any(1));cropped=body[ys[0]:ys[-1]+1]
            a,b=parts(cropped,4 if size=='Small' else 5)[3]
            word=cropped[:,a:b]
            l,r=parts(word,1)[0]
            sig=signature(word[:,l:r])
            key=f'{size}:{kind}:{threshold}'
            lib=dict(library()[key])
            lib['d:0']=lib.get('d:0',())+(sig,)
            lib['d:9']=lib.get('d:9',())+(sig,)
            with patch('chat_native.library',return_value={key:lib}):
                self.assertIsNone(recognise_mask(body,size,kind,threshold,generated={'1':'irrelevant'}))
            break
        else:self.fail('No usable captured Adena fixture')
