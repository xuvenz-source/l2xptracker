"""Offline Tahoma rasterisation comparison. Never feeds live OCR.

Run on Windows with locally installed Tahoma regular/bold. Outputs only
aggregate scores and character coverage, not font files or rendered glyphs.
"""
import argparse,hashlib,json,os,string
import PIL
from PIL import features
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from font_library import verified_profiles

CHARACTERS=string.ascii_letters+string.digits+string.punctuation
COVERAGE_THRESHOLDS=(80,112,140,175,210,240)

def trim(mask):
    y,x=np.nonzero(mask)
    return mask[y.min():y.max()+1,x.min():x.max()+1] if len(x) else None

def render_character(font,char):
    # Render in an oversized canvas before trimming; never resize a glyph.
    box=font.getbbox(char)
    w=max(1,box[2]-box[0]);h=max(1,box[3]-box[1])
    im=Image.new('L',(w+8,h+8))
    ImageDraw.Draw(im).text((4-box[0],4-box[1]),char,font=font,fill=255)
    return np.asarray(im)

def candidate_library(font,threshold):
    """Generate the complete printable non-space ASCII candidate inventory."""
    result={}
    for char in CHARACTERS:
        mask=trim(render_character(font,char)>=threshold)
        if mask is not None:result[char]=mask
    return result

def foreground_iou(a,b):
    """Foreground intersection over union; background pixels earn no credit."""
    a=np.asarray(a,dtype=bool);b=np.asarray(b,dtype=bool)
    union=np.count_nonzero(a|b)
    return float(np.count_nonzero(a&b))/union if union else 0.


def digit_separation(candidates):
    """Report all digit pairs within one foreground pixel, including exact ties."""
    pairs=[]
    for i,left in enumerate(string.digits):
        a=candidates.get(left)
        if a is None:continue
        for right in string.digits[i+1:]:
            b=candidates.get(right)
            if b is None or a.shape!=b.shape:continue
            distance=int(np.count_nonzero(a!=b))
            if distance<=1:
                pairs.append(dict(pair=left+right,different_pixels=distance))
    return pairs


def compare(candidates,reference):
    """Exact agreement and best same-dimension agreement, per known char."""
    known=len(reference);exact=0;shape=0;similarities=[]
    exact_chars=[];missing_chars=[];dimension_mismatches=[];ambiguous_chars=[]
    foreground_scores=[];digit_collisions=[];unique_exact=0
    signatures={}
    for char,glyph in candidates.items():
        signatures.setdefault((glyph.shape,glyph.astype(bool).tobytes()),[]).append(char)
    for char,variants in reference.items():
        glyph=candidates.get(char)
        scores=[1-float(np.mean(glyph!=v)) for v in variants if glyph is not None and glyph.shape==v.shape]
        best=max(scores,default=0.)
        foreground_scores.append(max((foreground_iou(glyph,v) for v in variants
                                      if glyph is not None and glyph.shape==v.shape),default=0.))
        if glyph is not None:
            aliases=signatures[(glyph.shape,glyph.astype(bool).tobytes())]
            unique_exact+=best==1. and len(aliases)==1
            if char in string.digits and any(other in string.digits and other!=char for other in aliases):
                digit_collisions.append(char)
        shape+=bool(scores);exact+=best==1.;similarities.append(best)
        if glyph is None:missing_chars.append(char)
        elif not scores:dimension_mismatches.append(char)
        if best==1.:exact_chars.append(char)
        if glyph is not None and len(signatures[(glyph.shape,glyph.astype(bool).tobytes())])>1:
            ambiguous_chars.append(char)
    return dict(known=known,exact=exact,same_dimensions=shape,mean_agreement=round(sum(similarities)/known,4) if known else 0.,
                unique_exact=unique_exact,
                mean_foreground_iou=round(sum(foreground_scores)/known,4) if known else 0.,
                digit_collision_characters=''.join(sorted(digit_collisions)),
                exact_characters=''.join(sorted(exact_chars)),
                missing_characters=''.join(sorted(missing_chars)),
                dimension_mismatch_characters=''.join(sorted(dimension_mismatches)),
                ambiguous_characters=''.join(sorted(ambiguous_chars)))

def run_calibration(font_dir,sizes=range(8,25)):
    sizes=tuple(sizes)  # Reuse one-shot iterators for both font weights.
    references=verified_profiles()
    rankings={p:[] for p in references}
    available=[];missing=[];font_hashes={}
    for style,name in (('Regular','tahoma.ttf'),('Bold','tahomabd.ttf')):
        path=Path(font_dir)/name
        if not path.is_file():missing.append(name);continue
        available.append(name)
        font_hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest()
        for size in sizes:
            font=ImageFont.truetype(str(path),size)
            # Render once per size and weight; threshold the same pixels.
            rasters={char:render_character(font,char) for char in CHARACTERS}
            for threshold in COVERAGE_THRESHOLDS:
                candidates={char:m for char,a in rasters.items() if (m:=trim(a>=threshold)) is not None}
                separation=digit_separation(candidates)
                for profile,reference in references.items():
                    score=compare(candidates,reference)
                    rankings[profile].append(dict(weight=style,pixels=size,coverage_threshold=threshold,candidate_characters=len(candidates),digit_near_pairs=separation,missing_digits=''.join(d for d in string.digits if d not in candidates),**score))
    for p,rows in rankings.items():
        rows.sort(key=lambda r:(-len(r['missing_digits']),-sum(p['different_pixels']==0 for p in r['digit_near_pairs']),r['unique_exact'],r['exact'],-len(r['digit_near_pairs']),r['mean_foreground_iou'],r['mean_agreement'],r['same_dimensions']),reverse=True)
        rankings[p]=rows[:5]
    return dict(status='offline_candidates_only',font_files_found=available,font_files_missing=missing,
                report_schema=2,font_sha256=font_hashes,
                rasterizer=dict(pillow=PIL.__version__,freetype=features.version_module('freetype2'),numpy=np.__version__),
                tested_sizes=list(sizes),coverage_thresholds=list(COVERAGE_THRESHOLDS),
                verified_characters={p:''.join(sorted(ref)) for p,ref in references.items()},
                best_candidates=rankings,
                notes='Pillow rasterisation and coverage thresholds are hypotheses, not the game renderer. Exact glyph agreement alone does not validate spacing, messages or live capture.')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font-dir',type=Path,default=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts')
    parser.add_argument('--min-size',type=int,default=8)
    parser.add_argument('--max-size',type=int,default=24)
    parser.add_argument('--output',type=Path,help='Optional JSON report path (must not already exist)')
    args=parser.parse_args()
    if not 6<=args.min_size<=args.max_size<=40:parser.error('sizes must be between 6 and 40 pixels')
    report=run_calibration(args.font_dir,range(args.min_size,args.max_size+1))
    payload=json.dumps(report,indent=2)
    if args.output is not None:
        try:
            with args.output.open('x',encoding='utf-8') as stream:stream.write(payload+'\n')
        except OSError as exc:parser.error(str(exc))
    print(payload)
    return 0 if report['font_files_found'] else 1

if __name__=='__main__':raise SystemExit(main())
