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
from observed_glyph_pairs import inspect_row,observed_index

MAX_ARCHIVE=128*1024*1024
MAX_MEMBER=4*1024*1024
MAX_LABELS=128
MAX_LABEL_BYTES=64*1024

def _read_labels(path):
    with Path(path).open('rb') as source:raw=source.read(MAX_LABEL_BYTES+1)
    if len(raw)>MAX_LABEL_BYTES:raise ValueError('Oversized label document')
    return strict_loads(raw.decode('utf-8'))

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
                or row['profile'] not in ('adena','consumable')
                or row['cohort'] not in ('baseline','expansion','control','negative')
                or not isinstance(row['text'],str) or not 1<=len(row['text'])<=160
                or ' '.join(row['text'].split())!=row['text']):
            raise ValueError('Invalid independent glyph row label')
    return document

def replay(path,document):
    labels=validate_labels(document)
    counts=Counter();word_counts=Counter();details=[]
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
                expected_words=expected.split()
                for mode in ('baseline','temporal'):
                    report=inspect_row(row,profile,temporal=mode=='temporal')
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
                details.append(entry)
    return dict(rows=len(details),details=details,
                row_counts=[dict(profile=p,cohort=c,mode=m,outcome=o,count=n) for (p,c,m,o),n in sorted(counts.items())],
                word_counts=[dict(profile=p,cohort=c,mode=m,outcome=o,count=n) for (p,c,m,o),n in sorted(word_counts.items())],
                scope='Exact observed-pair offline comparison. Cohort labels describe reviewed evidence, not independent gameplay accuracy.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('evidence');p.add_argument('labels')
    args=p.parse_args()
    print(json.dumps(replay(args.evidence,_read_labels(args.labels)),indent=2))
