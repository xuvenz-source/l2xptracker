"""Opt-in target geometry and guarded capture adapter; no polling or OCR."""
import numpy as np
from window_focus import capture_region

FIELDS = ('left', 'top', 'width', 'height')


def _rect(value, width, height, min_width, min_height, max_width, max_height):
    if not isinstance(value, dict) or set(value) != set(FIELDS):
        raise ValueError('Invalid target rectangle')
    x, y, w, h = (value[k] for k in FIELDS)
    if (any(type(v) is not int for v in (x,y,w,h)) or min(x,y)<0
            or not min_width<=w<=max_width or not min_height<=h<=max_height
            or x+w>width or y+h>height):
        raise ValueError('Target rectangle outside calibrated bounds')
    return dict(zip(FIELDS,(x,y,w,h)))


def validate_calibration(value):
    """Persist only detached, explicitly enabled, client-relative geometry."""
    fields = {'schema','enabled','title','window_class','width','height','frame','name'}
    if (not isinstance(value,dict) or set(value)!=fields
            or type(value['schema']) is not int or value['schema']!=1
            or type(value['enabled']) is not bool):
        raise ValueError('Unsupported target calibration')
    for key in ('title','window_class'):
        if not isinstance(value[key],str) or not value[key].strip():
            raise ValueError('Missing target window identity')
    w,h=value['width'],value['height']
    if any(type(v) is not int or v<100 for v in (w,h)):
        raise ValueError('Invalid target client size')
    frame=_rect(value['frame'],w,h,12,7,1024,256)
    name=_rect(value['name'],frame['width'],frame['height'],12,7,512,32)
    return dict(value,frame=frame,name=name)


def matches_binding(calibration, binding):
    return all(calibration[k]==binding[k] for k in ('title','window_class','width','height'))


def guarded_target_capture(api,target,calibration,desktop,grab,revision):
    """Return owned RGB frame or None. Caller interrupts on None.

    grab receives a desktop rectangle and returns RGB uint8 pixels.
    revision returns the current immutable session/window/policy token,
    or None while paused, unbound or otherwise disabled. No capture while
    unfocused, even if background chat tracking is enabled.
    """
    try:
        c=validate_calibration(calibration)
        binding={k:getattr(target,k) for k in ('title','window_class','width','height')}
        token=revision()
        if token is None or not c['enabled'] or not matches_binding(c,binding):
            return None
        def guarded_region():
            if (api.title(target.hwnd)!=target.title
                    or api.window_class(target.hwnd)!=target.window_class):
                return None
            region,_=capture_region(api,target,c['frame'],desktop,True)
            # Deliberately conservative for target evidence even in focus.
            if region is None or not api.region_clear(target.hwnd,region):
                return None
            return region
        before=guarded_region()
        if before is None or revision()!=token:
            return None
        pixels=grab(dict(before))
        if (not isinstance(pixels,np.ndarray) or pixels.dtype!=np.uint8
                or pixels.shape!=(before['height'],before['width'],3)):
            return None
        owned=pixels.copy()
        if guarded_region()!=before or revision()!=token:
            return None
        return owned
    except Exception:
        # Native window queries and desktop capture can fail during a rebind.
        # Optional target evidence must never break ordinary reward capture.
        return None


def target_draft(target,saved):
    """Translate persisted frame-relative name to editor client coordinates."""
    try:
        c=validate_calibration(saved)
        binding={k:getattr(target,k) for k in ('title','window_class','width','height')}
        if not matches_binding(c,binding):return {}
    except (ValueError,TypeError,AttributeError):
        return {}
    frame=c['frame']
    name=dict(c['name'],left=frame['left']+c['name']['left'],
              top=frame['top']+c['name']['top'])
    return dict(target_frame=frame,target_name=name,target_enabled=c['enabled'])


def calibration_from_draft(target,regions):
    """Reject half-completed geometry; saving no pair clears calibration."""
    frame=regions.get('target_frame')
    name=regions.get('target_name')
    if frame is None and name is None:return None
    if frame is None or name is None:
        raise ValueError('Select both Target frame and Target name, or clear the target frame.')
    frame=_rect(frame,target.width,target.height,12,7,1024,256)
    name=_rect(name,target.width,target.height,12,7,512,32)
    local=dict(name,left=name['left']-frame['left'],top=name['top']-frame['top'])
    return validate_calibration(dict(schema=1,enabled=regions.get('target_enabled',True),
        title=target.title,window_class=target.window_class,width=target.width,
        height=target.height,frame=frame,name=local))


def preserve_calibration(data, previous):
    """Retain valid optional target geometry on ordinary chat persistence."""
    if not isinstance(previous,dict):return data
    try:
        c=validate_calibration(previous.get('target_calibration'))
        if matches_binding(c,data):return dict(data,target_calibration=c)
    except (ValueError,TypeError,KeyError):pass
    return data
