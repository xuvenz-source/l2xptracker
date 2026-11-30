"""Locate the native compact player frame from its HP/MP bar geometry."""
import numpy as np


def fit_player_geometry(rgb):
    """Locate local fields and bars independently of crop origin and width.

    Prefer the matching full tracks, including their dim unfilled portions.
    The selected frame should include its margins and both status rows.
    Native UI width changes independently of glyph height.
    """
    if rgb.ndim!=3 or rgb.shape[2]!=3:return None
    h,w=rgb.shape[:2]
    if h<40 or w<80 or h*w>4_000_000:return None
    r,g,b=rgb.astype(np.int16).transpose(2,0,1)
    red=(r>80)&(r>1.5*g)&(r>1.5*b)
    blue=(b>65)&(b>1.5*r)&(b>1.15*g)
    def bands(mask):
        ys=np.flatnonzero(mask.sum(1)>=20)
        return [(int(z[0]),int(z[-1])+1) for z in np.split(ys,np.where(np.diff(ys)>1)[0]+1) if 5<=len(z)<=26]
    def edges(mask,t,e,track=False):
        xs=np.flatnonzero(mask[t:e].sum(0)>=max(2,round((e-t)*(.5 if track else .3))))
        if not len(xs):return None
        if track:
            # Ignore small isolated colour fragments outside the bar. Text
            # may interrupt the track, but most columns must still support it.
            groups=np.split(xs,np.where(np.diff(xs)>max(10,2*(e-t)))[0]+1)
            groups=[z for z in groups if len(z)>=max(20,round(.65*(z[-1]-z[0]+1)))]
            if len(groups)!=1:return None
            xs=groups[0]
        return int(xs[0]),int(xs[-1])+1
    def candidates(red,blue,track=False):
        found=[]
        for t,e in bands(red):
            for u,v in bands(blue):
                spacing=u-t
                if not 7<=spacing<=30 or not 0<=u-e<=max(5,round(spacing*.4)):continue
                # Native spacing varies slightly with mask threshold; retain
                # the proven native glyph crops within the original range.
                scale=1.0 if 10<=spacing<=15 else spacing/13
                if not .55<=scale<=2.4:continue
                if abs((e-t)-(v-u))>max(3,round(4*scale)):continue
                re,be=edges(red,t,e,track),edges(blue,u,v,track)
                if not re or not be:continue
                x,right=be
                if abs(re[0]-x)>max(3,round(3*scale)):continue
                if track and abs(re[1]-right)>max(3,round(3*scale)):continue
                right=max(right,re[1])
                width=right-x
                if width<max(65,round(65*scale)) or x<1 or right>=w-1:continue
                lv=dict(left=x+max(1,round(scale)),top=t-round(36*scale),width=round(18*scale),height=round(17*scale))
                xp_width=min(round(80*scale),width)
                xp=dict(left=(x+right)//2-xp_width//2,top=v+max(1,round(scale)),width=xp_width,height=round(14*scale))
                if any(z['left']<0 or z['top']<0 or z['left']+z['width']>w or z['top']+z['height']>h for z in (lv,xp)):continue
                bars={k:dict(left=x,top=a,width=width,height=b-a) for k,a,b in (('hp',t,e),('mp',u,v))}
                found.append((dict(level=lv,percent=xp),bars))
        return found

    # Empty HP/MP track pixels are dim but still retain their respective
    # colour. Require two matching track endpoints before using this path;
    # do not infer a width from the selected rectangle or the fill ratio.
    red_track=(r>=45)&(r-g>=8)&(r-b>=12)
    blue_track=(b>=40)&(b-g>=10)&(b-r>=15)
    tracks=candidates(red_track,blue_track,track=True)
    legacy=candidates(red,blue)
    if len(tracks)>1 or len(legacy)>1:return None
    if tracks:return tracks[0]
    # Preserve compatibility with the established full-bar calibration
    # when the dim tracks are not visible.
    if not legacy:return None
    regions,bars=legacy[0]
    # If dim pixels continue beyond the legacy fill-based endpoint, the
    # full width is not verified (possibly clipped). Never bind a short bar.
    for kind,mask in (('hp',red_track),('mp',blue_track)):
        z=bars[kind];x,y,w,h=(z[k] for k in ('left','top','width','height'))
        tail=mask[y:y+h,x+w:]
        if np.count_nonzero(tail.sum(0)>=max(2,round(h*.5)))>=5:return None
    return regions,bars


def fit_player_frame(rgb):
    result=fit_player_geometry(rgb)
    return result[0] if result is not None else None


def verified_player_frame(image,reader,include_bars=False,on_failure=None):
    """Confirm both candidate fields with the existing fixed-font/OCR reader."""
    geometry=fit_player_geometry(np.asarray(image.convert('RGB')))
    if geometry is None:
        if on_failure is not None:on_failure('geometry')
        return None
    regions,bars=geometry
    values={}
    for kind,r in regions.items():
        x,y,w,h=(r[k] for k in ('left','top','width','height'))
        value=reader(image.crop((x,y,x+w,y+h)),kind)
        if value is None:
            if on_failure is not None:on_failure(kind)
            return None
        values[kind]=value
    return (regions,values,bars) if include_bars else (regions,values)
