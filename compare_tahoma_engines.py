"""Offline digit-only comparison, never a live recognition configuration."""
import argparse
import hashlib
import json
import os
import string
from pathlib import Path

from PIL import ImageFont
from calibrate_tahoma import compare, digit_separation, render_character, trim, COVERAGE_THRESHOLDS
from experimental_tahoma import candidates, PROFILES
from font_library import verified_profiles, string_mask, mask_string


def score(glyphs, reference):
    digits={c:m for c,m in glyphs.items() if c in string.digits}
    verified={c:v for c,v in reference.items() if c in string.digits}
    owners={}
    for c,variants in verified.items():
        for mask in variants:owners.setdefault(mask_string(mask),set()).add(c)
    conflicts=sorted(c for c,m in digits.items()
                     if owners.get(mask_string(m),set())-{c})
    return dict(**compare(digits,verified),
                generated_digits=len(digits),
                missing_digits=''.join(c for c in string.digits if c not in digits),
                reference_conflict_digits=''.join(conflicts),
                digit_near_pairs=digit_separation(digits))


def ranking(row):
    return (-len(row['missing_digits']),
            -len(row['reference_conflict_digits']),
            -sum(p['different_pixels']==0 for p in row['digit_near_pairs']),
            row['unique_exact'],row['exact'],
            -len(row['digit_near_pairs']),row['mean_foreground_iou'])


def run(font_dir,sizes=range(8,25)):
    sizes=tuple(sizes)
    inventory=verified_profiles()
    references={p:inventory[p if p in ('Fixed status','Level badge') else p+' chat'] for p in PROFILES}
    pillow={p:[] for p in references}
    hashes={}
    for style,name in (('Regular','tahoma.ttf'),('Bold','tahomabd.ttf')):
        path=Path(font_dir)/name
        if not path.is_file():continue
        hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest()
        for size in sizes:
            font=ImageFont.truetype(str(path),size)
            rasters={c:render_character(font,c) for c in string.digits}
            for threshold in COVERAGE_THRESHOLDS:
                glyphs={c:m for c,a in rasters.items() if (m:=trim(a>=threshold)) is not None}
                for p,reference in references.items():
                    pillow[p].append(dict(weight=style,pixels=size,threshold=threshold,**score(glyphs,reference)))
    profiles={}
    for p,reference in references.items():
        native={c:string_mask(s) for c,s in candidates(p).items()}
        current=dict(parameters=PROFILES[p],**score(native,reference))
        best=sorted(pillow[p],key=ranking,reverse=True)[:5]
        profiles[p]=dict(verified_digits=''.join(sorted(c for c in reference if c in string.digits)),
                         current_gdi=current,best_direct_pillow=best)
    return dict(schema=1,font_sha256=hashes,tested_sizes=list(sizes),profiles=profiles,
                scope='Same pooled digit references for both engines. GDI uses current fixed profiles; Pillow searches direct sizes and thresholds. No claim of globally optimal rendering, held-out accuracy, or automatic promotion.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font-dir',type=Path,default=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    report=run(args.font_dir)
    payload=json.dumps(report,indent=2)
    if args.output:
        with args.output.open('x',encoding='utf-8') as stream:stream.write(payload+'\n')
    print(payload)
    return 0 if report['font_sha256'] and all(p['current_gdi']['generated_digits'] for p in report['profiles'].values()) else 1


if __name__=='__main__':raise SystemExit(main())
