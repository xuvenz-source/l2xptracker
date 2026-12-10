"""Native foreground controls from 0.63.56 final bundle, no original RGB."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from glyph_core import unpack_mask
from observed_glyph_pairs import build_pair_index,observed_index,inspect_row
from paired_glyphs import decode_masks_with_index
from test_06356_final_evidence import masks

CONTROLS={
12:('eJxjYBh4INDAwNzA4KDA0MDPwMfA4IBHKYcDAwsDg4IAgwMLkGBQwKOURbmNibFj4mm2SiYGAa6CDwdwK2USYmhkUPFkcZjQyMLBwsIhgFspIycLgyGXSpOKBkMTSxGTSwMeF7QUP2BqFbIUEmFwLOLkVKrBo9SJlYHRqZOpk4tBgZGlYyI+fykwAR3s0ujCySHQ4OTi0YBHLRufDDublLuSRAo/g5ziYucJeIwdlgAAWpkboA==','eJzdzzEOgjAUxvGv9YmFEGmIA3GqyODKDSo2Rs+hByBsJg6FqIGRM3gRdy/hUeQCdDXxG970G94f+P2kxcRCK9gIc0A7qNAgQEloGg6Ug9L6wVnbv70LB4KyfI1THqMGHUnLmgSRkOOU+YQ8yJpsg4Yqbqzjg9vpg3ucxwtsK99Prw5aTMGKjncBFKO2d3VhyIGpDRPSFuZgHdYLk5m33KfJOUK4eu4cXf+5LzVdGZM='),
13:('eJxjYBhSgMOBgfEAg4IAgwN7AzsDgwIepSwKDEwMDAIcDApMQIJBAI9SJsHDjAxHPJ422zQycLBaVCTgVsrIyeDQIKTSpODh0MTCxMTCgcfYliYGiVYhRyERBkcmS0YlBzxKnSw/MDp1ynRyMSjsZGmZaIdHqSJTA8NCl0aXVqCXmlw8JuBRKsAIdLCSwyKWFg4HRSUVBzxhwMzOx9zMqzyRx4i9gV/g4sITeIwdOgAA6UweQA==','eJxjYBhSgMOBgfEAg4IAgwN7AzsDgwIepSwKDEwMDAIcDApMQIJBAI9SJsHDjAxHPJ422zQyMLBaWCTgVsrIyeDQwKTSpMDh0MTCxMTCgcfYliYGiVYhRyERBkcmS0YlBzxKnQw/MDh1SnRyMSjsZGmZaIdHqSJTA8NCl0aXVqCXmlw8JuBRysAIxEoOixhaOBwUlVQc8IQBMxsPczOvsiCPEXsDm8DFhR34jB0yAAAbtRy6'),
14:('eJxjYBiugEOBgQnGdvgI5DMIMDAUAAkODKVMCgyMMLaCSwMDC4MMA0g1FsCoeMRhwxN1hodHIwo+KLnzybVwpRRwbHhSmWSBoTZwkoILp5rDCSGllA5BNZ+JKqxCKSwuTS6dTBhKBVoFlHiAyiUFlVz4hUQ0JrG4KTEpOSq5NGP6y6lD0Mjzg11Kx3wlFk0uEU/mx/KMgjITlXwa0JWyKLpwTJRoEFBy8RBkEmnlUmYU7GDoaPSYqOKAEQSSSiwePQk8gkpqHI1SKScFG1jVGFwclnhMUsEIAnZeJmU3OeZjEwUfH/gpY1FxoHnigyL1iU88LmENMmQAtRd72KICBQglQYRSqHGYMQAArss6PQ==','eJxjYBiugIOBgQnGdvgI4gswMBQACQ4MpUwKDIwwtoJLAwMLAw8DSDUWwKh4xGHDE3WGh0cjCj4oufPJtXCpFHBseFKZZIGhNlBIwYVTxaFDSMmlQ0DFY6IKi5ALi0uTSycThlKBVgEllklA5YJKLvxCIhqTGNyUmJQclVwaMf3l1CFo5PnBLqVjvhKLJpeIJ/NjeUZBmYlKPg3oSlkUXTgmSjQIKLl4CDKJtHIpMwp2MHQ0Al3igBEEkkosHj0OHIJKKhyNUiknBRtYVRhcHJZ4TFLBCAJ2XiZlNznmYxMFHzt8lLHIONAk+KBIfeITj0tYgwwZQO3FHraoQIEINagAMwYAZtw3PA=='),
}

def image(pair,profile):
    lo,hi=pair
    rgb=np.zeros((*lo.shape,3),np.uint8)
    if profile=='adena':
        rgb[lo]=(180,180,0);rgb[hi]=(195,195,0)
    else:
        rgb[lo]=(0,170,230);rgb[hi]=(0,170,250)
    return rgb

def control(i):
    return tuple(unpack_mask(zlib.decompress(base64.b64decode(x)),17,345) for x in CONTROLS[i])

class ObservedPairTests(unittest.TestCase):
    def setUp(self):
        observed_index.cache_clear()
        self.addCleanup(observed_index.cache_clear)

    def test_independent_known_shapes_not_same_capture_pair(self):
        # Two distinct low/high pairs with one label. Crossing them must
        # abstain even though both individual shapes are known.
        one=np.ones((9,1),bool)
        a=one.copy();a[1,0]=False
        b=one.copy();b[2,0]=False
        c=a.copy();c[3,0]=False
        enc=lambda m:np.packbits(m).tobytes().hex()
        lo,hi,pairs=build_pair_index([('l',9,1,enc(one),enc(b)),('l',9,1,enc(a),enc(c))],9)
        lookup=lambda p,t,h:lo if t==180 else hi
        self.assertEqual(decode_masks_with_index(one,c,'adena',3,lookup),('l','verified'))
        self.assertEqual(decode_masks_with_index(one,c,'adena',3,lookup,observed_pairs=pairs),(None,'no_common_segmentation'))
        self.assertEqual(decode_masks_with_index(a,c,'adena',3,lookup,observed_pairs=pairs),('l','verified'))

    def test_conflicts_are_not_removed_and_indexes_are_immutable(self):
        shape='ff80'
        lo,hi,pairs=build_pair_index([('l',9,1,shape,shape),('I',9,1,shape,shape)],9)
        mask=unpack_mask(bytes.fromhex(shape),9,1)
        self.assertEqual(decode_masks_with_index(mask,mask,'adena',3,lambda p,t,h:lo if t==180 else hi,observed_pairs=pairs),(None,'ambiguous_segmentation'))
        with self.assertRaises(TypeError):pairs[1][(b'a',b'b')]=frozenset({'x'})
        with self.assertRaises(ValueError):build_pair_index([('l',9,1,'ff81',shape)],9)

    def test_target_height_isolation_and_chat_baseline_padding(self):
        self.assertFalse(build_pair_index([('l',8,1,'ff','ff')],10)[2])
        self.assertFalse(build_pair_index([('l',8,1,'ff','ff')],12,allow_baseline_padding=True)[2])
        self.assertTrue(build_pair_index([('l',9,1,'ff80','ff80')],12,allow_baseline_padding=True)[2])

    def test_observed_only_training_and_reserved_temporal_controls(self):
        # Isolate the new corpus to measure its contribution; the next
        # test separately verifies the older corpus's veto authority.
        with patch('observed_glyph_pairs.profile_index',return_value={}):
            self.assertEqual(inspect_row(image(masks('insignia'),'adena'),'adena')['candidate'],
                             'You have earned Bloody Axe Insignia.')
            self.assertEqual(inspect_row(image(masks('shot'),'consumable'),'consumable')['candidate'],
                             'Use Soulshot: D-Grade.')
            for i in (12,13):
                rgb=image(control(i),'consumable')
                self.assertIsNone(inspect_row(rgb,'consumable')['candidate'])
                self.assertEqual(inspect_row(rgb,'consumable',temporal=True)['candidate'],'Use Soulshot: D-Grade.')
            self.assertIsNone(inspect_row(image(control(14),'adena'),'adena',temporal=True)['candidate'])

    def test_legacy_conflicting_label_vetoes_observed_pair(self):
        from observed_glyph_pairs import observed_word
        mask=unpack_mask(bytes.fromhex('ff80'),9,1)
        with patch('observed_glyph_pairs.profile_index',return_value={1:{bytes.fromhex('ff80'):{'I'}}}):
            self.assertEqual(observed_word(mask,mask,'consumable'),(None,'ambiguous_segmentation'))

    def test_unwitnessed_legacy_segmentation_still_vetoes(self):
        from observed_glyph_pairs import observed_word
        # A witnessed 'll' with two isolated l's is also recognized as
        # one joined group by the old corpus. Same spelling, two paths.
        mask=np.ones((9,1),bool)
        word=np.concatenate((mask,np.zeros((9,1),bool),mask),axis=1)
        joined=np.packbits(word).tobytes()
        with patch('observed_glyph_pairs.profile_index',return_value={3:{joined:{'ll'}}}):
            self.assertEqual(observed_word(word,word,'consumable'),(None,'independent_path_conflict'))

    def test_original_target_same_capture_pair_controls(self):
        from observed_target_pairs import analyze
        from target_tracking import target_name_mask_details
        for key in ('target275','target281'):
            lo,hi=masks(key,(18,125))
            gray=np.zeros(lo.shape,np.uint8);gray[lo]=160;gray[hi]=190
            rgb=np.repeat(gray[:,:,None],3,axis=2)
            pair,reason=target_name_mask_details(rgb)
            self.assertIsNone(analyze(pair,reason)['candidate'])
            self.assertEqual(analyze(pair,reason,temporal=True)['candidate'],'Ol Mahum Guerilla')
        self.assertIsNone(analyze(None,'empty',temporal=True)['candidate'])

    def test_complete_corpus_builds_without_mutating_legacy_indexes(self):
        from paired_glyphs import profile_index,THRESHOLDS
        from observed_glyph_data_06356 import RECORDS
        for profile in RECORDS:
            for height in (9,12):
                for temporal in (False,True):
                    t1,t2=THRESHOLDS[profile]
                    old=profile_index(profile,t1,height)
                    original={w:{b:frozenset(v) for b,v in shapes.items()} for w,shapes in old.items()}
                    lo,hi,pairs=observed_index(profile,height,temporal)
                    self.assertTrue(pairs)
                    self.assertEqual(old,original)
                    for width,bucket in pairs.items():
                        for (a,b),labels in bucket.items():
                            self.assertTrue(labels<=lo[width][a])
                            self.assertTrue(labels<=hi[width][b])

    def test_replay_rejects_bad_digest_before_png_access(self):
        import tempfile
        from pathlib import Path
        from glyph_pair_replay import replay,validate_labels
        doc=dict(schema=1,sha256='0'*64,rows={'row-02':dict(
            profile='adena',text='You have earned Bloody Axe Insignia.',cohort='control')})
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'sample.zip';path.write_bytes(b'not an archive')
            with self.assertRaisesRegex(ValueError,'digest mismatch'):replay(path,doc)
        doc['rows']['../row-02']=doc['rows']['row-02']
        with self.assertRaises(ValueError):validate_labels(doc)

    def test_observed_veto_reuses_exact_segment_packing(self):
        from paired_glyphs import decode_observed_masks,decode_masks_with_index
        shape=unpack_mask(bytes.fromhex('ff80'),9,1)
        word=np.concatenate((shape,np.zeros((9,1),bool),shape),axis=1)
        a,b,pairs=build_pair_index([('l',9,1,'ff80','ff80')],9)
        lookup=lambda p,t,h:a if t==180 else b
        with patch('paired_glyphs.np.packbits',wraps=np.packbits) as pack:
            self.assertEqual(decode_observed_masks(word,word,'adena',3,lookup,pairs),('ll','verified'))
            self.assertEqual(pack.call_count,2)
        # Verify the cached result did not change the uncached policy.
        self.assertEqual(decode_masks_with_index(word,word,'adena',3,lookup,observed_pairs=pairs),('ll','verified'))
        self.assertEqual(decode_masks_with_index(word,word,'adena',3,lookup),('ll','verified'))


    def test_observed_search_prepares_geometry_and_indexes_once(self):
        from paired_glyphs import decode_observed_masks
        glyph=np.ones((9,1),bool)
        word=np.concatenate((glyph,np.zeros((9,1),bool),glyph),axis=1)
        key=np.packbits(glyph).tobytes()
        joined=np.packbits(word).tobytes()
        pair={1:{(key,key):{'l'}}}
        for ambiguous in (False,True):
            index={1:{key:{'l'}}}
            if ambiguous:index[3]={joined:{'ll'}}
            with patch('paired_glyphs.next_ink_columns',wraps=__import__('glyph_core').next_ink_columns) as following,patch(
                    'paired_glyphs.segment_end_columns',wraps=__import__('glyph_core').segment_end_columns) as ends,patch(
                    'paired_glyphs._search_prepared',wraps=__import__('paired_glyphs')._search_prepared) as search:
                lookup=unittest.mock.Mock(return_value=index)
                actual=decode_observed_masks(word,word,'adena',3,lookup,pair)
                self.assertEqual(actual,(None,'independent_path_conflict') if ambiguous else ('ll','verified'))
                self.assertEqual(lookup.call_args_list,[unittest.mock.call('adena',180,9),unittest.mock.call('adena',195,9)])
                following.assert_called_once()
                ends.assert_called_once()
                self.assertEqual(search.call_count,2)
        lookup=unittest.mock.Mock(return_value=index)
        self.assertEqual(decode_observed_masks(word,np.zeros_like(word),'adena',3,lookup,pair),(None,'boundary'))
        lookup.assert_not_called()

    def test_malformed_packed_hex_whitespace_rejected(self):
        for raw in ('ff  ','  ff','    '):
            with self.subTest(raw=raw),self.assertRaisesRegex(ValueError,'Incorrect glyph byte count'):
                build_pair_index([('l',9,1,raw,'ff80')],9)

if __name__=='__main__':unittest.main()
