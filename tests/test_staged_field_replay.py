"""Archive replay opt-in compares independent field outputs, never events."""
import hashlib,io,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from test_06356_final_evidence import masks
from test_reviewed_1053 import row
from test_sp_grade_1149 import GRADE,pair
from staged_field_replay import decode_numeric,inspect_grade,grade_reference
from reward_digit_audit import inspect_observed_fields
from glyph_pair_replay import replay


def image(lo,hi,profile):
    rgb=np.zeros((*lo.shape,3),np.uint8)
    if profile=='xp':
        rgb[lo]=(235,0,235);rgb[hi]=(245,0,245)
    else:
        rgb[lo]=(0,170,230);rgb[hi]=(0,170,250)
    return rgb


def grade_row():
    # Recombine retained grade pixels with two bounded placeholder
    # words. This checks field isolation, not full message recognition.
    lo,hi=pair(GRADE[0])
    prefix=np.zeros((9,20),bool)
    prefix[:,1:4]=True;prefix[:,9:15]=True
    masks=[np.pad(np.concatenate((prefix[:,:15],np.zeros((9,5),bool),m),axis=1),((4,4),(4,4))) for m in (lo,hi)]
    return image(*masks,'consumable')


class StagedFieldReplayTests(unittest.TestCase):
    def test_numeric_dispatch_and_no_implicit_expansion(self):
        with patch('staged_field_replay.decode_field',return_value=(1622,'verified')) as xp,patch(
                'sp_grade_1149.decode',return_value=(82,'verified')) as sp,patch(
                'adena_digits_1053.decode',return_value=(228,'verified')) as adena:
            lo,hi=masks('xp')
            report=inspect_observed_fields((lo,hi),'xp',staged=True)
            self.assertEqual([f['staged_06359']['value'] for f in report['fields']],[1622,82])
            self.assertEqual(xp.call_count,1);self.assertEqual(sp.call_count,1)
            self.assertFalse(adena.called)
            self.assertNotIn('staged_06359',inspect_observed_fields((lo,hi),'xp')['fields'][0])
        lo,hi=masks('xp')
        lo=lo.copy();hi=hi.copy()
        hi[0,0]=True
        self.assertEqual(inspect_observed_fields((lo,hi),'xp',staged=True)['status'],'non_nested')

    def test_grade_geometry_and_independent_reference(self):
        self.assertEqual(grade_reference('Use Soulshot: D-Grade.'),'D-Grade.')
        self.assertIsNone(grade_reference('Use Soulshot: O-Grade.'))
        rgb=grade_row()
        result=inspect_grade(rgb)
        self.assertIsNone(result['followup_06357']['value'])
        self.assertEqual(result['staged_06359']['value'],'D-Grade.')
        self.assertIsNone(inspect_grade(rgb[4:])['staged_06359']['value'])
        self.assertIsNone(inspect_grade(row(1))['staged_06359']['value'])

    def test_bound_archive_comparison_is_opt_in_and_field_only(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'evidence.zip'
            entries=[('row-01',image(*masks('xp'),'xp'),'xp','You have acquired 1,622 XP and 82 SP.'),
                     ('row-02',grade_row(),'consumable','Use Soulshot: D-Grade.')]
            with zipfile.ZipFile(path,'w') as z:
                for folder,rgb,_,_ in entries:
                    png=io.BytesIO();Image.fromarray(rgb).save(png,format='PNG')
                    z.writestr(folder+'/raw.png',png.getvalue())
            labels=dict(schema=1,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        rows={f:dict(profile=p,text=t,cohort='control') for f,_,p,t in entries})
            old=replay(path,labels);new=replay(path,labels,staged=True)
            self.assertNotIn('staged_scope',old)
            self.assertIn('staged_scope',new)
            self.assertEqual(old['row_counts'],new['row_counts'])
            self.assertNotIn('grade_fields',old['details'][1])
            self.assertEqual(new['details'][1]['grade_fields']['staged_06359']['outcome'],'correct')
            staged=[r for r in new['field_counts'] if r['mode']=='staged_06359']
            self.assertEqual({r['field'] for r in staged},{'xp','sp','grade'})
