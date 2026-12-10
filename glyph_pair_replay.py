"""Offline replay of observed glyph pairs against independently labelled chat crops.

The label document is bound to exact archive bytes. Manifest OCR text is
never ground truth. Only selected raw PNG members are decoded, without
extracting files or invoking OCR. This tool has no tracking authority.
"""
import argparse,hashlib,io,json,re,zipfile
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image
from diagnostic_json import strict_loads
from observed_glyph_pairs import inspect_row
from reward_digit_audit import inspect_observed_fields
from chat_native import colour_mask
from paired_glyphs import THRESHOLDS

MAX_ARCHIVE=128*1024*1024
MAX_MEMBER=4*1024*1024
MAX_LABELS=128
MAX_LABEL_BYTES=64*1024

def _read_labels(path):
    with Path(path).open('rb') as source:raw=source.read(MAX_LABEL_BYTES+1)
    if len(raw)>MAX_LABEL_BYTES:raise ValueError('Oversized label document')
    return strict_loads(raw.decode('utf-8'))

def numeric_labels(profile,text):
    """Independent reviewer text is used only for scoring decoded fields."""
    if profile=='xp':
        match=re.fullmatch(r'You have acquired ((?:[1-9][0-9]{0,6})|(?:[1-9][0-9]{0,2}(?:,[0-9]{3}){1,2})) XP and (0|[1-9][0-9]{0,6}) SP\.',text)
        if match and len(match[1].replace(',',''))<=7:
            return dict(xp=int(match[1].replace(',','')),sp=int(match[2]))
    elif profile=='adena_numeric':
        match=re.fullmatch(r'You have (?:obtained|earned) ([1-9][0-9]{0,6}) Adena\.',text)
        if match:return dict(adena=int(match[1]))
    return None

def validate_labels(document):
    if (not isinstance(document,dict) or set(document)!={'schema','sha256','rows'}
            or type(document['schema']) is not int or document['schema']!=1
            or not isinstance(document['sha256'],str)
            or not re.fullmatch('[0-9a-f]{64}',document['sha256'])
            or not isinstance(document['rows'],dict) or not 1<=len(document['rows'])<=MAX_LABELS):
        raise ValueError('Invalid bound glyph label document')
    for folder,row in document['rows'].items():
        if (not isinstance(folder,str) or not re.fullmatch(r'row-[0-9]{2,6}',folder)
                or not isinstance(row,dict) or set(row)!={'profile','text','cohort'}
                or row['profile'] not in ('item','adena','consumable','xp','adena_numeric')
                or row['cohort'] not in ('baseline','expansion','control','negative')
                or not isinstance(row['text'],str) or not 1<=len(row['text'])<=160
                or ' '.join(row['text'].split())!=row['text']):
            raise ValueError('Invalid independent glyph row label')
        if row['profile'] in ('xp','adena_numeric') and numeric_labels(row['profile'],row['text']) is None:
            raise ValueError('Invalid independent numeric label')
    return document

def replay(path,document,*,latest=False,reviewed=False,followup=False,staged=False,glyph_coverage=False,collectors=None):
    labels=validate_labels(document)
    coverage,chat_coverage=collectors if collectors is not None else (None,None)
    if glyph_coverage and collectors is None:
        from numeric_glyph_coverage import NumericGlyphCoverage
        coverage=NumericGlyphCoverage()
        from chat_glyph_coverage import ChatGlyphCoverage
        chat_coverage=ChatGlyphCoverage()
    counts=Counter();word_counts=Counter();field_counts=Counter();details=[]
    with Path(path).open('rb') as source:
        source.seek(0,2)
        if source.tell()>MAX_ARCHIVE:raise ValueError('Oversized archive')
        source.seek(0)
        if hashlib.file_digest(source,'sha256').hexdigest()!=labels['sha256']:
            raise ValueError('Label archive digest mismatch')
        source.seek(0)
        with zipfile.ZipFile(source) as z:
            members=z.infolist()
            if len(members)>4096 or len({m.filename for m in members})!=len(members):
                raise ValueError('Duplicate or excessive archive members')
            for folder,label in sorted(labels['rows'].items()):
                member=z.getinfo(folder+'/raw.png')
                if member.file_size>MAX_MEMBER:raise ValueError('Oversized chat PNG')
                with z.open(member) as stream:raw=stream.read(MAX_MEMBER+1)
                if len(raw)>MAX_MEMBER:raise ValueError('Oversized chat PNG')
                with Image.open(io.BytesIO(raw)) as img:
                    w,h=img.size
                    if img.format!='PNG' or img.mode!='RGB' or not 30<=w<=2048 or not 11<=h<=40:
                        raise ValueError('Unsupported chat row image')
                    row=np.asarray(img).copy()
                profile,expected,cohort=(label[k] for k in ('profile','text','cohort'))
                entry=dict(row=folder,profile=profile,cohort=cohort,expected=expected)
                if profile in ('xp','adena_numeric'):
                    kind='xp' if profile=='xp' else 'adena'
                    expected_fields=numeric_labels(profile,expected)
                    masks=tuple(colour_mask(row,kind,t) for t in THRESHOLDS[kind])
                    report=inspect_observed_fields(masks,kind,latest=latest,reviewed=reviewed,followup=followup,staged=staged,
                                                   coverage=coverage,sample_id=folder)
                    fields={f['field']:f for f in report['fields']}
                    modes=('baseline','temporal')+(('expanded_06357',) if latest or reviewed or followup or staged else ())
                    if reviewed or followup or staged:modes+=('reviewed_06357',)
                    if followup or staged:modes+=('followup_06357',)
                    if staged:modes+=('staged_06359',)
                    entry['pair_gaps']={name:f['pair_gaps'] for name,f in fields.items() if 'pair_gaps' in f}
                    if followup:
                        entry['followup_pair_gaps']={name:f['followup_pair_gaps'] for name,f in fields.items() if 'followup_pair_gaps' in f}
                    for mode in modes:
                        results={}
                        for field,truth in expected_fields.items():
                            actual=fields.get(field,{}).get(mode,{}).get('value')
                            reason=fields.get(field,{}).get(mode,{}).get('reason',report['status'])
                            outcome='abstained' if actual is None else 'correct' if actual==truth else 'wrong'
                            field_counts[profile,cohort,mode,field,outcome]+=1
                            results[field]=dict(value=actual,expected=truth,reason=reason,outcome=outcome)
                        entry[mode]=dict(fields=results,status=report['status'])
                    details.append(entry)
                    continue
                expected_words=expected.split()
                for mode in (('independent',) if profile=='item' else ('baseline','temporal')):
                    if profile=='item':
                        from chat_glyph_coverage import inspect_green_row
                        report=inspect_green_row(row,coverage=chat_coverage,sample_id=folder)
                    else:
                        report=inspect_row(row,profile,temporal=mode=='temporal',
                            coverage=chat_coverage if mode=='temporal' else None,sample_id=folder)
                    actual=report['candidate']
                    outcome='abstained' if actual is None else 'correct' if actual==expected else 'wrong'
                    counts[profile,cohort,mode,outcome]+=1
                    words=report['words']
                    aligned=len(words)==len(expected_words)
                    for i,word in enumerate(words):
                        value=word['candidate']
                        result='unaligned' if not aligned else 'abstained' if value is None else 'correct' if value==expected_words[i] else 'wrong'
                        word_counts[profile,cohort,mode,result]+=1
                    entry[mode]=dict(outcome=outcome,**report)
                if staged and profile=='consumable':
                    from staged_field_replay import inspect_grade,grade_reference
                    # Decode first; independently reviewed reference is
                    # consulted only for field scoring, never selection.
                    grades=inspect_grade(row)
                    truth=grade_reference(expected)
                    if truth is not None:
                        entry['grade_fields']={}
                        for mode,result in grades.items():
                            actual=result['value']
                            outcome='abstained' if actual is None else 'correct' if actual==truth else 'wrong'
                            field_counts[profile,cohort,mode,'grade',outcome]+=1
                            entry['grade_fields'][mode]=dict(result,expected=truth,outcome=outcome)
                details.append(entry)
    from observed_numeric_pairs import coverage_summary
    report=dict(rows=len(details),details=details,numeric_coverage=coverage_summary(),
                row_counts=[dict(profile=p,cohort=c,mode=m,outcome=o,count=n) for (p,c,m,o),n in sorted(counts.items())],
                word_counts=[dict(profile=p,cohort=c,mode=m,outcome=o,count=n) for (p,c,m,o),n in sorted(word_counts.items())],
                field_counts=[dict(profile=p,cohort=c,mode=m,field=f,outcome=o,count=n) for (p,c,m,f,o),n in sorted(field_counts.items())],
                scope='Exact observed-pair offline comparison. Cohort labels describe reviewed evidence, not independent gameplay accuracy. reviewed_06357 includes previously reserved captures; followup_06357 includes the separately staged 04:21 training rows.')

    if staged:
        report['staged_scope']='0.63.59 field expansions include reviewed training rows. XP is unchanged from followup_06357; SP, Adena and grade are scored separately. Grade candidates are not consumable messages. Coverage queues retain their earlier corpus for comparable rankings.'
    if coverage is not None:
        report['numeric_glyph_review']=coverage.summary()
        report['chat_glyph_review']=chat_coverage.summary()
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('evidence');p.add_argument('labels')
    p.add_argument('--latest',action='store_true',help='Include separately scored 0.63.57 numeric expansion')
    p.add_argument('--reviewed',action='store_true',help='Include in-sample reviewed pairs; not holdout results')
    p.add_argument('--followup',action='store_true',help='Include staged 04:21 evidence pairs; not an independent holdout')
    p.add_argument('--staged-06359',action='store_true',help='Compare reviewed 0.63.59 numeric and grade fields; offline only')
    p.add_argument('--glyph-coverage',action='store_true',help='Rank unresolved numeric and chat glyphs separately by profile')
    args=p.parse_args()
    print(json.dumps(replay(args.evidence,_read_labels(args.labels),latest=args.latest,reviewed=args.reviewed,followup=args.followup,staged=args.staged_06359,glyph_coverage=args.glyph_coverage),indent=2))
