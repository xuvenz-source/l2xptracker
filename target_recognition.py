"""Offline composition of independently trained presence and name profiles.

This deliberately does not accept an OCR fallback as proof of identity.
Only a known-present frame and a unique native candidate may yield a
name. The result is a candidate, not a kill or an archive mutation.
"""
from target_tracking import name_crop,clean_target
from target_calibration import FIELDS


class TargetRecognition:
    def __init__(self,presence,glyphs,name):
        self.presence=presence
        self.glyphs=glyphs
        self.name={k:name[k] for k in FIELDS}

    def recognize(self,frame):
        try:state=self.presence.classify(frame)
        except Exception:return dict(state='unknown',name=None,reason='presence_error')
        if state=='no_target':return dict(state=state,name=None,reason='absence')
        if state!='target':return dict(state='unknown',name=None,reason='presence_unknown')
        try:
            crop=name_crop(frame,self.name)
            if crop is None:return dict(state='target',name=None,reason='crop_geometry')
            name,reason=self.glyphs.read_details(crop)
            name=clean_target(name)
        except Exception:return dict(state='target',name=None,reason='glyph_error')
        if name is None or reason!='verified':return dict(state='target',name=None,reason=reason if reason!='verified' else 'name_grammar')
        return dict(state='target',name=name,reason='verified')
