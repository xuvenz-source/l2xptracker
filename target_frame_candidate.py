"""Offline composed positive-frame and exact-name candidate reader.

No scheduler, OCR fallback, target absence inference or archive authority.
Only the reviewed icon geometry can dispatch the native name reader.
"""
from target_icon_witness import inspect
from target_tracking import clean_target,name_crop,target_name_mask_details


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
