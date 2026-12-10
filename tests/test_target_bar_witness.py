"""Palette and transition research must never turn an uncertain track into a death."""
import hashlib,tempfile,unittest,zipfile
from pathlib import Path
import numpy as np
from target_bar_audit import REGION
from target_bar_witness import inspect_track,training_bounds,FILLED_LOW,FILLED_HIGH,EMPTY_LOW,EMPTY_HIGH
from target_bar_witness_replay import replay,transitions
from target_evidence import TargetEvidence,evidence_zip_bytes
from test_target_frame_candidate import named_fixture


def frame(columns,*,upper=False):
    rgb=named_fixture()
    rgb[25:32]=0
    track=rgb[27:31,6:156]
    track[:,:columns]=np.asarray(FILLED_HIGH if upper else FILLED_LOW,np.uint8)[:,None,:]
    track[:,columns:]=np.asarray(EMPTY_HIGH if upper else EMPTY_LOW,np.uint8)[:,None,:]
    return rgb


class BarWitnessTests(unittest.TestCase):
    def test_filled_partial_and_empty_tracks(self):
        for columns in (0,1,9,98,150):
            for upper in (False,True):
                r=inspect_track(frame(columns,upper=upper),REGION)
                self.assertEqual(r['status'],'filled_track' if columns else 'empty_track')
                self.assertEqual(r['columns'],columns)
                self.assertEqual(r['prefix_columns'],columns or None)

    def test_no_red_is_not_sufficient_for_empty_track(self):
        rgb=frame(0);rgb[27:31,6:156]=0
        self.assertEqual(inspect_track(rgb,REGION)['reason'],'empty_palette')
        self.assertIsNone(inspect_track(rgb,REGION)['columns'])
        rgb=frame(0);rgb[:,2:17]=0
        self.assertEqual(inspect_track(rgb,REGION)['reason'],'icon_mismatch')
        self.assertIsNone(inspect_track(rgb,REGION)['columns'])
        for bad in (np.zeros((45,160,3),np.uint8),np.full((45,160,3),255,np.uint8),frame(0)[:44]):
            self.assertEqual(inspect_track(bad,REGION)['status'],'unknown')
        self.assertEqual(inspect_track(frame(0),None)['reason'],'unsupported_geometry')

    def test_red_prefix_does_not_authorize_unreviewed_tail(self):
        rgb=frame(9);rgb[27,155,0]=68
        self.assertEqual(inspect_track(rgb,REGION),dict(status='red_prefix_only',reason='empty_palette',columns=None,prefix_columns=9))
        rgb=frame(9);rgb[28,6]=(122,28,25)
        self.assertEqual(inspect_track(rgb,REGION)['reason'],'filled_palette')
        rgb=frame(9);rgb[29,7]=0
        self.assertEqual(inspect_track(rgb,REGION)['reason'],'inconsistent_red_geometry')

    def test_fixed_training_bounds_reproduced_without_mutation(self):
        a,b=frame(9),frame(150,upper=True);c=frame(0,upper=True)
        saved=[x.copy() for x in (a,b,c)]
        self.assertEqual(training_bounds((x,REGION) for x in (a,b,c)),(FILLED_LOW,FILLED_HIGH,EMPTY_LOW,EMPTY_HIGH))
        self.assertTrue(all(np.array_equal(x,y) for x,y in zip((a,b,c),saved)))
        with self.assertRaises(ValueError):training_bounds([(a,None)])
        with self.assertRaises(ValueError):training_bounds([(c,REGION)])

    def test_transitions_require_contiguous_named_witnesses(self):
        def row(i,columns,name='Bee',second=None,geometry='a'):
            return dict(id=i,columns=columns,name=name,geometry=geometry,captured=f'2026-12-10T10:00:{i if second is None else second:02d}')
        rows=[row(1,9),row(2,0),row(3,150),row(4,None),row(5,0),row(7,150),row(8,0,'Ant'),row(9,150,'Ant',second=12),row(10,0,'Ant',second=13,geometry='b'),row(11,0,None,second=14),row(12,150,second=15)]
        r=transitions(rows)
        self.assertEqual(r['counts'],dict(red_to_empty=1,empty_to_red=1,unavailable=2,discontinuity=4))
        self.assertEqual([(d['previous_id'],d['id']) for d in r['changes']],[(1,2),(2,3)])

    def test_bound_replay_keeps_unknown_samples_as_breaks(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'bundle.zip';recorder=TargetEvidence()
            for i,n in enumerate((9,0,150,0),1):
                self.assertTrue(recorder.record(f'2026-12-10T10:00:0{i}',frame(n),REGION))
            with zipfile.ZipFile(p,'w') as z:z.writestr('target-evidence.zip',evidence_zip_bytes(recorder.snapshot()))
            doc=dict(schema=1,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),labels={str(i):dict(state='target',name='Kadif Werewolf') for i in (1,2,4)})
            r=replay(p,doc)
            self.assertEqual(r['counts'],dict(target_filled_track=1,target_empty_track=2,unlabelled=1))
            self.assertEqual(r['transitions']['counts'],dict(red_to_empty=1,unavailable=1))
            with self.assertRaisesRegex(ValueError,'training cohort'):replay(p,doc,training=True)
            with self.assertRaisesRegex(ValueError,'digest mismatch'):replay(p,dict(doc,sha256='0'*64))

if __name__=='__main__':unittest.main()
