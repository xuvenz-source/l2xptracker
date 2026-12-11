"""Offline composed positive-frame and exact-name candidate reader.

No scheduler, OCR fallback, target absence inference or archive authority.
Only the reviewed icon geometry can dispatch the native name reader.
"""
import numpy as np
from target_icon_witness import inspect
from target_bar_audit import REGION
from target_tracking import clean_target,name_crop,target_name_mask_details


# Exact additional layout observed in the 2026-12-11 09:38 UTC bundle.
# The original two-icon foreground witness matched only offset (12,1)
# on 24/32 frames. No offset search, scaling or relaxed palette in live use.
EXPANDED_NAME=dict(left=32,top=4,width=124,height=19)


def reviewed_native_geometry(frame,region):
    """Map only the two reviewed calibrations into the original witness."""
    if not isinstance(frame,np.ndarray) or frame.dtype!=np.uint8:return None
    if frame.shape==(45,160,3) and region==REGION:
        return frame,REGION
    if frame.shape==(46,173,3) and region==EXPANDED_NAME:
        return frame[1:46,12:172],REGION
    return None


def native_frame_candidate(frame,region):
    mapped=reviewed_native_geometry(frame,region)
    if mapped is None:return frame_candidate(frame,region)
    return frame_candidate(*mapped)


def native_name_details(frame,region):
    from target_pairs_06357 import analyze
    masks,reason=target_name_mask_details(name_crop(frame,region))
    return analyze(masks,reason,followup=True)


def frame_candidate(frame,region,*,_name_reader=None):
    """Return independently gated evidence, not a verified target identity."""
    presence=inspect(frame,region)
    result=dict(presence=presence['state'],presence_reason=presence['reason'],
                name=None,name_reason='presence_unwitnessed')
    if presence['state']!='target':return result
    reader=native_name_details if _name_reader is None else _name_reader
    try:
        details=reader(frame,region)
        name=clean_target(details['candidate'])
        reason=details['reason']
        if not isinstance(reason,str):raise ValueError('Invalid name reason')
    except Exception:
        result['name_reason']='reader_error';return result
    result['name_reason']=reason if reason!='candidate' or name else 'name_grammar'
    if reason=='candidate' and name is not None:result['name']=name
    return result
