"""Compare reduced globe allocations and text fitting with 0.63.39 rendering."""
import unittest
from unittest.mock import Mock
import numpy as np
from PIL import Image,ImageDraw
from ornate_globe import SS,art_layers,centered,font_at

def previous_art_layers(d):
    n=d*SS
    axis=(np.arange(n,dtype=np.float32)+.5)*2/n-1
    # Coordinates are immutable broadcast views of one scanline, not two
    # retained n-by-n float arrays. Downstream arithmetic is unchanged.
    x=np.broadcast_to(axis[None,:],(n,n))
    y=np.broadcast_to(axis[:,None],(n,n))
    r=np.sqrt(x*x+y*y)
    # Directional metal gradient plus concentric bevels.
    light=np.clip(.52-.32*x-.38*y,0,1)
    def shade(a,b,t):
        return np.asarray(a,dtype=np.float32)+t[...,None]*(np.asarray(b,dtype=np.float32)-a)
    metal=shade((72,61,42),(185,161,109),light)
    rgb=metal.copy()
    for radius,col in ((.884,(18,18,22)),(.849,(118,99,69)),(.836,(10,11,14)),(.797,(69,57,48))):
        rgb[r<radius]=col
    cavity=r<.784
    vignette=np.clip(1-r/.82,0,1)
    dark=shade((12,13,16),(38,42,50),vignette)
    rgb[cavity]=dark[cavity]
    alpha=np.where(r<=.925,255,0).astype(np.uint8)
    # Top and bottom diamond-shaped bronze finials, like the reference.
    diamond=(np.abs(x)/.151+np.abs(np.abs(y)-.885)/.105<=1)
    diamond_inner=(np.abs(x)/.126+np.abs(np.abs(y)-.885)/.082<=1)
    finial=diamond & (np.abs(y)>=.862)
    rgb[finial]=(176,153,104)
    rgb[diamond_inner & finial]=(62,53,38)
    alpha[finial]=255
    # Elliptical glass reflection, tilted upward to the right.
    xx=x+.26;yy=y+.43
    u=.82*xx-.57*yy;v=.57*xx+.82*yy
    gloss=np.clip(1-((u/.31)**2+(v/.135)**2),0,1)**.35*.15
    gloss*=cavity
    return x,y,r,rgb.astype(np.uint8),alpha,cavity,gloss

def previous_centered(draw,text,n,y,size,maximum,stroke):
    font=font_at(max(8,size))
    while size>8 and draw.textbbox((0,0),text,font=font,stroke_width=stroke)[2]>maximum:
        size-=1;font=font_at(size)
    box=draw.textbbox((0,0),text,font=font,stroke_width=stroke)
    draw.text(((n-(box[2]-box[0]))/2-box[0],y-(box[3]-box[1])/2-box[1]),text,font=font,fill=(250,247,242,255),stroke_width=stroke,stroke_fill=(11,10,14,255))

class GlobeRenderEfficiencyTests(unittest.TestCase):
    def test_static_art_is_byte_identical_at_multiple_diameters(self):
        for diameter in (80,83,120,240):
            with self.subTest(diameter=diameter):
                expected=previous_art_layers(diameter)
                actual=art_layers.__wrapped__(diameter)
                for before,after in zip(expected,actual):
                    self.assertEqual(before.dtype,after.dtype)
                    self.assertEqual(before.shape,after.shape)
                    np.testing.assert_array_equal(before,after)

    def test_text_fit_remains_pixel_identical_with_one_fewer_measurement(self):
        for text,size,maximum,stroke in (('89%',30,200,1),('449 / 505',40,90,2),('—',8,50,1),('1234567 / 1234567',18,20,1)):
            with self.subTest(text=text,size=size,maximum=maximum):
                before=Image.new('RGBA',(240,240))
                after=before.copy()
                original=ImageDraw.Draw(before)
                changed=ImageDraw.Draw(after)
                a=Mock(wraps=original)
                b=Mock(wraps=changed)
                previous_centered(a,text,240,120,size,maximum,stroke)
                centered(b,text,240,120,size,maximum,stroke)
                self.assertEqual(before.tobytes(),after.tobytes())
                self.assertLessEqual(b.textbbox.call_count,a.textbbox.call_count)
                if text=='89%':self.assertEqual(b.textbbox.call_count,a.textbbox.call_count-1)


    def test_exact_text_metrics_reused_across_images_positions_and_fill(self):
        from ornate_globe import _text_bounds
        _text_bounds.clear();self.addCleanup(_text_bounds.clear)
        for text,size,maximum,stroke in (('89%',30,200,1),('449 / 505',40,90,2),('—',8,50,1),('1234567 / 1234567',18,20,1)):
            for y in (70,120,155):
                before=Image.new('RGBA',(240,240),(16,24,31,255))
                after=before.copy()
                reference=ImageDraw.Draw(before)
                draw=ImageDraw.Draw(after)
                previous_centered(reference,text,240,y,size,maximum,stroke)
                original=draw.textbbox
                draw.textbbox=Mock(wraps=original)
                centered(draw,text,240,y,size,maximum,stroke)
                self.assertEqual(before.tobytes(),after.tobytes())
                if y!=70:draw.textbbox.assert_not_called()
                else:self.assertGreater(draw.textbbox.call_count,0)

    def test_text_metric_keys_distinguish_font_mode_stroke_and_text(self):
        from ornate_globe import _text_bounds,text_bounds
        _text_bounds.clear();self.addCleanup(_text_bounds.clear)
        draw=ImageDraw.Draw(Image.new('RGBA',(240,240)))
        draw.textbbox=Mock(wraps=draw.textbbox)
        for font,text,stroke,mode in ((font_at(18),'89%',1,'L'),(font_at(19),'89%',1,'L'),
                                     (font_at(18),'88%',1,'L'),(font_at(18),'89%',2,'L'),
                                     (font_at(18),'89%',1,'1')):
            draw.fontmode=mode
            actual=text_bounds(draw,text,font,stroke)
            self.assertEqual(actual,font.getbbox(text,mode=mode,stroke_width=stroke))
        self.assertEqual(draw.textbbox.call_count,5)
        draw.fontmode='L'
        text_bounds(draw,'89%',font_at(18),1)
        self.assertEqual(draw.textbbox.call_count,5)

    def test_metric_cache_bounded_does_not_own_fonts_or_long_labels(self):
        import gc,weakref
        from ornate_globe import _text_bounds,text_bounds,TEXT_BOUNDS_LIMIT
        _text_bounds.clear();self.addCleanup(_text_bounds.clear)
        draw=ImageDraw.Draw(Image.new('RGBA',(240,240)))
        # An uncached font is collectable even while its metric key exists.
        font=font_at.__wrapped__(18);witness=weakref.ref(font)
        text_bounds(draw,'89%',font,1)
        del font;gc.collect()
        self.assertIsNone(witness())
        font=font_at(18)
        for i in range(TEXT_BOUNDS_LIMIT+10):
            text_bounds(draw,str(i),font,1)
        self.assertEqual(len(_text_bounds),TEXT_BOUNDS_LIMIT)
        before=tuple(_text_bounds)
        text_bounds(draw,'1'*65,font,1)
        self.assertEqual(tuple(_text_bounds),before)
