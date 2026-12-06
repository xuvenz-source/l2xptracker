"""Selected vital miss replay: quantify profile agreement without live promotion."""
import unittest
import numpy as np
from bundle_06347_1328_vitals import cases
from vital_digits import exact_native_pair,recognise_vital_gray
from vitals import _fill_from_mask,compatible_pair

class Bundle1328VitalsTests(unittest.TestCase):
    def test_recorded_fill_geometry_and_native_guard(self):
        counts=[0,0,0]
        expected=[(260,387),(260,387),(259,387)]+[(255,380)]*2+[(195,380)]*6+[(57,380)]*4
        for i,kind,gray,masks in cases():
            pair=exact_native_pair(gray)
            self.assertEqual(pair,expected[i])
            fractions=[_fill_from_mask(mask) for mask in masks]
            self.assertEqual(fractions[0],96/153 if i<5 else 72/153 if i<11 else None)
            self.assertIsNone(recognise_vital_gray(gray,fractions[0]))
            for j,f in enumerate(fractions):
                counts[j]+=int(compatible_pair(pair,f))
            if i>=11:self.assertEqual(fractions,[None,None,None])
        self.assertEqual(counts[:2],[0,9])
        self.assertEqual(counts[2],9)
        print('1328 VITAL PROFILE AGREEMENT:',counts,'of 15 selected misses; no live promotion')

    def test_blank_and_disconnected_fill_controls(self):
        for _,_,gray,masks in cases():
            for mask in masks:
                blank=np.zeros_like(mask)
                self.assertIsNone(recognise_vital_gray(gray,_fill_from_mask(blank)))
                detached=blank.copy();detached[:,90:100]=True
                self.assertIsNone(recognise_vital_gray(gray,_fill_from_mask(detached)))


    def test_moderate_extension_is_sparse_not_independent_fill_proof(self):
        """A matching numeric ratio must not promote disconnected colour."""
        for i,kind,gray,masks in cases():
            if i>=11:continue
            strong,moderate,relaxed=masks
            production=_fill_from_mask(strong)
            candidate=_fill_from_mask(moderate)
            if i in (3,4):
                self.assertEqual(candidate,production)
                continue
            end=round(production*strong.shape[1])
            extended=round(candidate*strong.shape[1])
            self.assertEqual(extended-end,7)
            extra=moderate[:,end:extended].sum(0)
            self.assertEqual(int(extra[-1]),3)
            self.assertGreaterEqual(int(np.count_nonzero(extra==0)),2)
            self.assertLess(int(extra.sum()),15)
            # There is no continuous run of qualifying new columns.
            self.assertFalse(np.all(extra>=3))
        # The looser profile overextends one crop and rejects another
        # on sparse coverage. Neither is a safe recovery.
        from vitals import _fill_geometry
        overshoots=[];sparse=[]
        for i,_,gray,masks in cases():
            f,reason=_fill_geometry(masks[2].sum(0),masks[2].shape[0])
            if f is not None and f>exact_native_pair(gray)[0]/exact_native_pair(gray)[1]+.04:
                overshoots.append(i)
            if reason=='sparse_coverage':sparse.append(i)
        self.assertEqual(overshoots,[3])
        self.assertIn(6,sparse)
