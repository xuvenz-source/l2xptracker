"""Preserve HUD placement order and exact alpha conversion."""
import random
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from hud import hud_position,safe_position
from hud_layout import overlaps
from ornate_globe import premultiplied_bgra


def reference_position(geo,chat,desktop,preferred,size,extra,additional):
    # Prior eager implementation. Preferred positioning is unchanged.
    w,h=size
    if preferred is not None:
        pos=safe_position(geo,chat,desktop,preferred,size,extra)
        if pos is not None:return pos
    x,y,width,height=geo
    if width<w+24 or height<h+24:return None
    candidates=((width-w-12,12),(12,12),(width-w-12,height-h-12),(12,height-h-12))
    if additional:
        candidates+=tuple((a,d) for d in (height-h-12,12,max(0,(height-h)//2)) for a in range(12,max(13,width-w-11),w+12))
    for a,d in candidates:
        if any(overlaps(a,d,w,h,r) for r in (chat,*extra) if r):continue
        if desktop and not (desktop['left']<=x+a and desktop['top']<=y+d and x+a+w<=desktop['left']+desktop['width'] and y+d+h<=desktop['top']+desktop['height']):continue
        return x+a,y+d
    return None


class HudPlacementEfficiencyTests(unittest.TestCase):
    def test_free_corner_does_not_enumerate_secondary_slots(self):
        geo=(0,0,1920,1080)
        chat=dict(left=0,top=900,width=400,height=180)
        with patch('hud.range',side_effect=AssertionError('unnecessary secondary slot scan'),create=True):
            self.assertEqual(hud_position(geo,chat,size=(120,120),additional=True),(1788,12))

    def test_random_layouts_match_old_priority_and_bounds(self):
        rng=random.Random(6325)
        def rect(x,y,w,h):
            return dict(left=x,top=y,width=w,height=h)
        for _ in range(600):
            width,height=rng.randint(80,3840),rng.randint(80,2160)
            geo=(rng.randint(-1920,1000),rng.randint(-300,300),width,height)
            size=(rng.randint(80,400),rng.randint(50,400))
            chat=rect(rng.randint(0,width),rng.randint(0,height),rng.randint(50,700),rng.randint(30,300))
            desktop=rng.choice([None,rect(-1920,0,3840,1080),rect(0,0,1920,1080)])
            preferred=rng.choice([None,(rng.randint(-100,width),rng.randint(-100,height))])
            extra=tuple(rect(rng.randint(0,width),rng.randint(0,height),rng.randint(80,400),rng.randint(60,400)) for _ in range(rng.randint(0,8)))
            for additional in (False,True):
                args=(geo,chat,desktop,preferred,size,extra,additional)
                self.assertEqual(hud_position(*args),reference_position(*args))

    def test_secondary_slots_keep_original_order(self):
        geo=(0,0,1000,700);size=(120,120)
        chat=dict(left=0,top=0,width=1000,height=180)
        extra=(dict(left=0,top=540,width=140,height=160),dict(left=850,top=540,width=150,height=160))
        self.assertIsNone(hud_position(geo,chat,size=size,extra=extra))
        self.assertEqual(hud_position(geo,chat,size=size,extra=extra,additional=True),(144,568))


def reference_bgra(image):
    rgba=np.asarray(image.convert('RGBA'),dtype=np.uint16)
    a=rgba[:,:,3:4]
    rgb=(rgba[:,:,:3]*a+127)//255
    return np.concatenate((rgb[:,:,::-1],a),axis=2).astype(np.uint8).tobytes()


class GlobeAlphaEfficiencyTests(unittest.TestCase):
    def test_exact_conversion_across_all_alpha_and_colour_values(self):
        # Every channel/alpha pair, including 0, 255 and rounding boundaries.
        v=np.arange(256,dtype=np.uint8)
        rgba=np.empty((256,256,4),dtype=np.uint8)
        rgba[:,:,0]=v[None,:]
        rgba[:,:,1]=255-v[None,:]
        rgba[:,:,2]=v[:,None]
        rgba[:,:,3]=v[:,None]
        im=Image.fromarray(rgba,'RGBA')
        before=im.tobytes()
        self.assertEqual(premultiplied_bgra(im),reference_bgra(im))
        self.assertEqual(im.tobytes(),before)

    def test_other_image_modes_and_realistic_sizes(self):
        rng=np.random.default_rng(6325)
        for w,h in ((1,1),(80,80),(120,146),(240,266)):
            im=Image.fromarray(rng.integers(0,256,(h,w,4),dtype=np.uint8),'RGBA')
            for source in (im,im.convert('RGB'),im.convert('L'),im.convert('P')):
                self.assertEqual(premultiplied_bgra(source),reference_bgra(source))
