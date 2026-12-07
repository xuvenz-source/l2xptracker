"""Developer-only diagnostic ZIP replay; no live capture, OCR or event writes.

A recorded result is a previous observation, not ground truth. Reuse its OCR
vote only when the next requested padded image and resampling mode match
exactly. Never substitute votes based on text, a row label, or image similarity.
"""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import re
from unittest.mock import patch
import zipfile

import numpy as np
from PIL import Image
from ocr_evidence import LINE_PROFILE,NUMERIC_PROFILE,OCR_PASS_PROFILES

MAX_ARCHIVE=128*1024*1024
MAX_MEMBERS=1024
MAX_ROWS=128
MAX_PASSES=32
MAX_MANIFEST=2*1024*1024
MAX_PNG=16*1024*1024
MAX_RAW_PIXELS=180000
MAX_OCR_PIXELS=16_000_000
ACCEPTED=('line','template_line','xp_recovered')
PARTIAL=('xp_partial','sp_partial')
REVIEWS=('uncertain:xp','uncertain:adena','uncertain:item','uncertain:consumable')


class ReplayStop(BaseException):
    """A missing/mismatched vote must escape pipeline recovery handlers."""
    def __init__(self,reason):self.reason=reason


class EvidenceSink:
    """Enable the recorded evidence path without retaining or exporting rows."""
    def record(self,*args,**kwargs):pass


def read_member(archive,name,limit):
    info=archive.getinfo(name)
    if info.is_dir() or info.flag_bits&1 or not 0<=info.file_size<=limit:
        raise ValueError('Unsupported diagnostic member size or encoding')
    with archive.open(info) as source:
        data=source.read(limit+1)
    if len(data)!=info.file_size or len(data)>limit:
        raise ValueError('Diagnostic member size mismatch')
    return data


def read_png(archive,name,mode,max_pixels):
    data=read_member(archive,name,MAX_PNG)
    with Image.open(io.BytesIO(data),formats=['PNG']) as image:
        w,h=image.size
        if image.format!='PNG' or image.mode!=mode or not 0<w*h<=max_pixels:
            raise ValueError('Unsupported diagnostic image geometry or mode')
        image.load()
        return np.array(image)


def sample_inputs(archive,sample):
    folder=sample.get('folder')
    if not isinstance(folder,str) or not re.fullmatch(r'row-[0-9]{2,3}',folder):
        raise ValueError('Invalid diagnostic row folder')
    row=read_png(archive,folder+'/raw.png','RGB',MAX_RAW_PIXELS)
    if sample.get('row_shape')!=list(row.shape):
        raise ValueError('Diagnostic row shape mismatch')
    physical=sample.get('physical_rows',1)
    if type(physical) is not int or physical not in (1,2) or row.shape[0]%physical:
        raise ValueError('Unsupported physical row layout')
    if sample.get('failed_attempts'):
        raise ReplayStop('recorded_failed_attempt')
    passes=sample.get('passes')
    if not isinstance(passes,list) or len(passes)>MAX_PASSES:
        raise ValueError('Invalid recorded OCR passes')
    schema=sample.get('ocr_pass_schema')
    if 'ocr_pass_schema' in sample and (type(schema) is not int or schema!=1):
        raise ValueError('Unsupported OCR pass schema')
    seen=set()
    for i,entry in enumerate(passes):
        if not isinstance(entry,dict):
            raise ValueError('Invalid recorded OCR pass')
        name=entry.get('image')
        if (not isinstance(name,str) or not re.fullmatch(r'ocr-[0-9]{2,3}\.png',name)
                or name in seen or not isinstance(entry.get('text'),str)
                or len(entry['text'])>16384 or type(entry.get('nearest')) is not bool):
            raise ValueError('Invalid recorded OCR pass metadata')
        if ('profile' in entry and entry['profile'] not in OCR_PASS_PROFILES) or (schema==1 and 'profile' not in entry):
            raise ValueError('Invalid recorded OCR preparation profile')
        if physical==2 and 'profile' in entry and entry['profile']!=LINE_PROFILE:
            raise ValueError('Invalid wrapped OCR preparation profile')
        if physical==2 and (entry.get('physical_row')!=i//3+1 or entry.get('attempt')!=i%3+1):
            raise ReplayStop('unsupported_wrapped_order')
        seen.add(name)
    if physical==2 and len(passes)!=6:
        raise ReplayStop('unsupported_wrapped_order')
    return list(np.split(row,physical,axis=0)),passes


def compare_outcome(old_kind,old_text,results,parse):
    from tracker import parse_xp_resolution
    def event(kind,text):
        if kind in PARTIAL or kind=='xp_recovered':
            return parse_xp_resolution(kind,text)
        return parse(text) if kind in ACCEPTED else None
    if len(results)!=1:
        if not results and old_kind in ACCEPTED:return 'accepted_withheld'
        if not results and old_kind in PARTIAL:return 'partial_withheld'
        return 'outcome_count_changed'
    kind,text=results[0]
    if old_kind in ACCEPTED:
        if kind not in ACCEPTED:return 'accepted_withheld'
        previous=event(old_kind,old_text);actual=event(kind,text)
        return 'same_event' if previous is not None and previous==actual else 'accepted_changed'
    if old_kind in PARTIAL:
        previous=event(old_kind,old_text)
        actual=event(kind,text)
        if previous is None:return 'invalid_recorded_sample'
        if actual is None:return 'partial_withheld'
        if actual[:3]!=previous[:3]:return 'partial_changed'
        # A partially credited reward is already a counted event. Preserve
        # every known field before calling a completed reading a recovery.
        for old,new in zip(previous[3:],actual[3:]):
            if old is not None:
                if new is None:return 'partial_withheld'
                if old!=new:return 'partial_changed'
        if kind in ACCEPTED:return 'candidate_recovery'
        return 'same_partial' if kind==old_kind and text==old_text else 'partial_preserved'
    if kind in ACCEPTED:
        return 'candidate_recovery' if event(kind,text) is not None else 'unparseable_accept'
    if kind==old_kind and text==old_text:return 'same_review'
    return 'partial_or_review_changed'

def replay_sample(archive,sample,colours,templates,tahoma):
    import tracker
    import experimental_tahoma
    row_id=sample.get('folder')
    old_kind=sample.get('kind');old_text=sample.get('text')
    known_kind=isinstance(old_kind,str) and old_kind in ACCEPTED+PARTIAL+REVIEWS
    result=dict(row=row_id,previous_kind=old_kind if known_kind else None,requested_ocr=0,matched_votes=0,
                recorded_votes=0,unused_votes=0,matched_numeric_votes=0,matched_profile_votes=0,matched_legacy_votes=0)
    try:
        if not known_kind or not isinstance(old_text,str) or len(old_text)>65536:
            raise ValueError('Invalid diagnostic outcome')
        rows,passes=sample_inputs(archive,sample)
        result['recorded_votes']=len(passes)
        def match_prepared(image,nearest,numeric=False):
            result['requested_ocr']+=1
            index=result['matched_votes']
            if index>=len(passes):raise ReplayStop('missing_recorded_vote')
            entry=passes[index]
            if nearest!=entry['nearest']:raise ReplayStop('ocr_resampling_changed')
            profile=NUMERIC_PROFILE if numeric else LINE_PROFILE
            if 'profile' in entry and entry['profile']!=profile:raise ReplayStop('ocr_profile_changed')
            expected=read_png(archive,row_id+'/'+entry['image'],'L',MAX_OCR_PIXELS)
            actual=np.asarray(image)
            if actual.shape!=expected.shape or not np.array_equal(actual,expected):
                raise ReplayStop('ocr_input_changed')
            result['matched_votes']+=1
            result['matched_numeric_votes']+=int(numeric)
            result['matched_profile_votes' if 'profile' in entry else 'matched_legacy_votes']+=1
            return entry['text']
        def vote(im,config='--psm 7',nearest=False):
            if config!='--psm 7':raise ReplayStop('unsupported_ocr_config')
            return match_prepared(tracker.padded(im,nearest=nearest),nearest)
        def numeric_vote(image,*,nearest=False):
            # The current isolated retry has a fixed PSM 8 and digit
            # whitelist. Older exports retain exact prepared pixels, order
            # and resampling but do not independently record the PSM.
            return match_prepared(image,nearest,numeric=True)
        # No live OCR may escape the recorded-vote replacement. Keep the
        # experimental choice explicit and restore process flags on exit.
        with patch.object(experimental_tahoma,'ENABLED',True),patch.object(experimental_tahoma,'_active',tahoma),patch.object(
                tracker,'single_ocr',side_effect=vote),patch.object(tracker,'single_numeric_ocr',side_effect=numeric_vote),patch.object(tracker.pytesseract,'image_to_string',
                side_effect=ReplayStop('unrecorded_ocr_path')),patch.object(tracker,'evidence_png',return_value=b''):
            outcomes=list(tracker.configured_ocr_rows(rows,colours,use_templates=templates,evidence=EvidenceSink()))
        result['status']=compare_outcome(old_kind,old_text,outcomes,tracker.parse)
        result['new_kinds']=[kind for kind,_ in outcomes]
    except ReplayStop as stop:
        result['status']=stop.reason
    except (KeyError,ValueError,OSError,TypeError,zipfile.BadZipFile,Image.DecompressionBombError):
        result['status']='invalid_recorded_sample'
    except Exception:
        result['status']='replay_error'
    result['unused_votes']=max(0,result['recorded_votes']-result['matched_votes'])
    return result


def replay_archive(path,*,tahoma):
    """Return privacy-minimized row-level outcomes and bounded aggregate counts."""
    from chat_style import validate_colours
    from version import VERSION
    if type(tahoma) is not bool:raise ValueError('Choose Tahoma on or off explicitly')
    path=Path(path)
    if not 0<path.stat().st_size<=MAX_ARCHIVE:raise ValueError('Unsupported diagnostic archive size')
    with zipfile.ZipFile(path) as archive:
        members=archive.infolist()
        names=[info.filename for info in members]
        if len(names)>MAX_MEMBERS or len(set(names))!=len(names):
            raise ValueError('Invalid or duplicate diagnostic archive members')
        manifest=json.loads(read_member(archive,'manifest.json',MAX_MANIFEST))
        if not isinstance(manifest,dict):raise ValueError('Invalid diagnostic manifest')
        samples=manifest.get('samples')
        if not isinstance(samples,list) or len(samples)>MAX_ROWS or not all(isinstance(s,dict) for s in samples):
            raise ValueError('Invalid diagnostic sample list')
        folders=[s.get('folder') for s in samples]
        if not all(isinstance(f,str) and re.fullmatch(r'row-[0-9]{2,3}',f) for f in folders) or len(set(folders))!=len(folders):
            raise ValueError('Invalid or duplicate row folders')
        if samples:
            colours=validate_colours(manifest.get('colours'))
            templates=manifest.get('templates')
            if type(templates) is not bool:raise ValueError('Missing recorded template setting')
            results=[replay_sample(archive,s,colours,templates,tahoma) for s in samples]
        else:
            templates=None;results=[]
    source_version=manifest.get('version')
    if not isinstance(source_version,str) or not re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,3}',source_version):
        source_version=None
    return dict(schema=1,source_version=source_version,decoder_version=VERSION,
                templates=templates,tahoma=tahoma,rows=len(results),
                scope='Recorded prior outcomes, not independent ground truth. No actual Tesseract, game capture, reward recording or archive extraction. Votes reused only on exact prepared input/resampling parity, including fixed isolated numeric retries. New preparation profiles must also match the requested OCR path. Historical manifests without profiles rely on current fixed call path and recorded order; matched legacy votes are counted separately. Fewer requests may leave unused votes. Changed accepted events require visual review.',
                counts=dict(Counter(r['status'] for r in results)),details=results)


def strict_ok(report):
    # Newly accepted review/partial candidates are observations, not
    # proof of correctness. A strict run checks replay completeness and
    # prevents changes/losses of previously accepted events or credited fields.
    allowed={'same_event','same_review','same_partial','partial_preserved','candidate_recovery','partial_or_review_changed'}
    return report['rows']>0 and all(r['status'] in allowed for r in report['details'])


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('--tahoma',choices=('on','off'),required=True,help='Explicit comparison setting; old exports do not record it reliably')
    parser.add_argument('--strict',action='store_true',help='Exit nonzero on incomplete replay or changed previously accepted event')
    args=parser.parse_args(argv)
    try:report=replay_archive(args.archive,tahoma=args.tahoma=='on')
    except (OSError,ValueError,KeyError,zipfile.BadZipFile):
        parser.exit(2,'Invalid or unsupported diagnostic archive.\n')
    print(json.dumps(report,indent=2))
    return 1 if args.strict and not strict_ok(report) else 0


if __name__=='__main__':
    raise SystemExit(main())
