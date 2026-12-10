"""Reviewed 0.63.58 07:28 foreground masks; no scenery or OCR votes."""
import base64,zlib,unittest
import numpy as np
from glyph_core import unpack_mask
from verified_rewards_06330 import recognise

FIXTURES=(
('adena','You have earned Bloody Axe Insignia.',12,211,
 'eJxrY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFz5x2PBEneHh0YiCD0ru/XItXCkFHBueVD6yEEnpEGTynGDE0jFTicVzspono8tMRkGFmUoOjRyBTAonlVgcJwqpOHxUdOpUcElSUFIRUvEwUORScDmpfuDnJKWaDsElGoEq/D01LC5FLp1GLIouHBMlGgSUXDwEmURauZQZBTsYOho9Jqo4tHk2CilLMLN4dDYpuM00cklw9GwQFNAUUpkpUPFBySbxgU2moJwN/8THx3s4LOexK1XKufTDfAoDjFDagQEDQJVKYMrwQCg+IAYARc4+FQ==',
 'eJxrYmBQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAwYGBwAPEYFY84bHiizvDwaETBByV3PrkWLpUCjg1PKpMsRFI6BJk8JxixdExUYuGcrOLJ6DKRUVBhopJDI0cgk4KnEovDRCEVh4+KTp0KLEkKSipCKh4GilwKLifVD/ycpFTTIbBEI1CFv6eGxaXIpdOIRdGFY6JEg4CSi4cgk0grlzKjYAdDR6PHRBWHNo9GIWUJJhaPTiYFt5lGLgmMngyCAppCKp0CBReUTBIf2GQKytnwTzzc3sOhKceuVCnn0gvzKQwwQmkHBgwAVSqBKQMFfEAMADoOOFQ='),
('item','You have obtained Varnish.',9,151,
 'eJxrYGBQYACCJgYHBiYOBQYmRoYOBiCbgYGRBUiAMAMTg8IRhw1P1BmS7hXqSFQIyoR2PG108GgUUJnIoCIg5MIpoMTSMYmjkSOQScFTiUVjgUqnkAIDp6CKIJPAIhaXSTUcgU6ewk8cAiYpuSuxKLpwTBRoEFjUMUmFo2GRikujCwdLh6CSAQOTp6CKgyBDi0cnU6eAwQUlE4YHEg9nebRLMbJNFLIUAgAGdCYD',
 'eJwVhjEKwjAYRr/GIL9bUpciDjFkcHDo4KBblIDt2MELeAN3h1ZE0s12dJKewCM4eABPIAj1HtYH7/FyQKHjCAtGCiyAR/dAwLv8BQOe9t72sHvvZ9FCjrf+W1gqhArARehIaO5rKihjKlV8ejMlUxhII5louLscKFunw9baWm80nziqkIvG14byxrjCEfdSx8BKGitxSkpWivil53hEn2tyHgX9KlyGP02JJCs='),
)


def fixture(record):
    kind,name,h,w,*encoded=record
    lo,hi=(unpack_mask(zlib.decompress(base64.b64decode(v)),h,w) for v in encoded)
    rgb=np.zeros((18,345,3),np.uint8);crop=rgb[5:5+h,23:23+w]
    crop[lo]=(185,185,0) if kind=='adena' else (0,240,0)
    crop[hi]=(255,255,0) if kind=='adena' else (0,255,0)
    return rgb


class FinalEvidenceTests(unittest.TestCase):
    def test_reviewed_complete_masks(self):
        for record in FIXTURES:
            kind,name=record[:2]
            self.assertEqual(recognise(fixture(record),kind),name)

    def test_changed_pixel_wrong_colour_and_clipped_geometry_abstain(self):
        for record in FIXTURES:
            kind=record[0];rgb=fixture(record)
            changed=rgb.copy();changed[9,40]=0 if changed[9,40].any() else (255,255,0) if kind=='adena' else (0,255,0)
            self.assertIsNone(recognise(changed,kind))
            self.assertIsNone(recognise(rgb,'item' if kind=='adena' else 'adena'))
            self.assertIsNone(recognise(rgb[5:],kind))

if __name__=='__main__':unittest.main()
