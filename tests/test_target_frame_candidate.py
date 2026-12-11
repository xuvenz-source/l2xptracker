"""Offline icon-gated name dispatch, including original 551 foreground masks."""
import base64,zlib,unittest
from unittest.mock import Mock
import numpy as np
from glyph_core import unpack_mask
from target_frame_candidate import frame_candidate,native_frame_candidate,reviewed_native_geometry,EXPANDED_NAME
from target_bar_audit import REGION
from test_target_icon_witness import fixture

NAME_551=(
'eJxjYKAMMCkwTOw4AmSwJID5QgwsAmoOQIYKRH7Bw6cHjSzPdVoWgLlsDBNVOIQ0Ok5pQqQtbDoVgua7XxH0AHMZk1Q8GWY0KfR0OYD5nIJKHjxHBNlSgiDKXSo+OTjJtU+WmUChs4kAAIsUGDU=',
'eJxjYKAMMCkwTOwAMVgSwHwhBhYBNhBDBSK/4OGTg0KWfo2WBmAuG8NEFQ4hjY5DnBBpDZlOBQd59yuCHmAuo5KKJ8OEJoWWLgcwn1NQyYPniCBTihBEuUvGJQcnmXYBmQkUOpsIAADchBP1')


def named_fixture():
    frame=fixture();crop=frame[4:22,19:144]
    lo,hi=(unpack_mask(zlib.decompress(base64.b64decode(v)),18,125) for v in NAME_551)
    crop[lo]=160;crop[hi]=190
    return frame


class FrameCandidateTests(unittest.TestCase):
    def test_actual_name_mask_and_independent_icon_gate(self):
        frame=named_fixture();result=frame_candidate(frame,REGION)
        self.assertEqual(result,dict(presence='target',presence_reason='icon_witness',
                                     name='Kadif Werewolf',name_reason='candidate'))
        frame[:,2:17]=0
        result=frame_candidate(frame,REGION)
        self.assertEqual(result['presence'],'unknown');self.assertIsNone(result['name'])
        self.assertEqual(result['name_reason'],'presence_unwitnessed')

    def test_exact_expanded_layout_preserves_reviewed_name_and_icon_gate(self):
        original=named_fixture()
        expanded=np.zeros((46,173,3),np.uint8)
        expanded[1:46,12:172]=original
        mapped,region=reviewed_native_geometry(expanded,EXPANDED_NAME)
        np.testing.assert_array_equal(mapped,original)
        self.assertEqual(region,REGION)
        self.assertEqual(native_frame_candidate(expanded,EXPANDED_NAME),
                         frame_candidate(original,REGION))
        self.assertEqual(native_frame_candidate(expanded,dict(EXPANDED_NAME,left=31))['presence_reason'],
                         'unsupported_geometry')
        # A shifted icon or unsupported crop cannot be rescued by searching.
        expanded[8:21,14:29]=0
        self.assertEqual(native_frame_candidate(expanded,EXPANDED_NAME)['presence_reason'],'icon_mismatch')
        self.assertIsNone(reviewed_native_geometry(expanded[:45],EXPANDED_NAME))

    def test_no_name_work_without_presence(self):
        reader=Mock(side_effect=AssertionError('must not run'))
        frame=np.zeros((45,160,3),np.uint8)
        self.assertIsNone(frame_candidate(frame,REGION,_name_reader=reader)['name'])
        self.assertIsNone(frame_candidate(named_fixture(),dict(REGION,left=20),_name_reader=reader)['name'])
        reader.assert_not_called()

    def test_reader_errors_and_non_candidate_names_abstain(self):
        frame=fixture()
        for details,expected in ((dict(candidate='Bee',reason='ambiguous'),'ambiguous'),
                                 (dict(candidate='unknown',reason='candidate'),'name_grammar'),
                                 (dict(candidate='Bee',reason=None),'reader_error')):
            result=frame_candidate(frame,REGION,_name_reader=lambda *args:details)
            self.assertIsNone(result['name']);self.assertEqual(result['name_reason'],expected)
            self.assertEqual(result['presence'],'target')
        reader=Mock(side_effect=RuntimeError('failure'))
        self.assertEqual(frame_candidate(frame,REGION,_name_reader=reader)['name_reason'],'reader_error')

if __name__=='__main__':unittest.main()
