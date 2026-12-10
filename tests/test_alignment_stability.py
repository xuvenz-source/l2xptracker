import unittest
import numpy as np
from chat_style import stabilize_alignment,CUSTOM_COLOURS


class AlignmentStabilityTests(unittest.TestCase):
    def setUp(self):
        self.rgb=np.zeros((113,345,3),np.uint8)
        for top in (1,19,37,55,73,91):
            self.rgb[top:top+9,24:80]=(0,170,255)
        self.previous=(18,13,True);self.measured=(18,14,True)

    def test_blank_boundaries_retain_previous_phase(self):
        self.assertEqual(stabilize_alignment(self.previous,self.measured,self.rgb,self.rgb.copy(),CUSTOM_COLOURS),self.previous)

    def test_boundary_ink_in_either_frame_prevents_stabilization(self):
        changed=self.rgb.copy();changed[13,24:80]=(0,170,255)
        for current,old in ((changed,self.rgb),(self.rgb,changed)):
            self.assertEqual(stabilize_alignment(self.previous,self.measured,current,old,CUSTOM_COLOURS),self.measured)

    def test_pitch_confidence_geometry_or_row_count_changes_not_suppressed(self):
        for previous,measured,old in (
                ((17,13,True),self.measured,self.rgb),
                ((18,13,False),self.measured,self.rgb),
                (self.previous,(18,14,False),self.rgb),
                (self.previous,self.measured,None),
                (self.previous,self.measured,self.rgb[:-1]),
                ((18,4,True),(18,5,True),self.rgb)):
            self.assertEqual(stabilize_alignment(previous,measured,self.rgb,old,CUSTOM_COLOURS),measured)


if __name__=='__main__':unittest.main()
