"""Offline exact glyph segmentation and index-build parity benchmark.

Reference routines preserve the pre-consolidation algorithm. Timings are
isolated local wall time, not gameplay accuracy, OCR or application CPU.
Archives are optional, read in memory only; no captured text is emitted.
"""
import argparse,hashlib,io,json,re,time,zipfile
from pathlib import Path
from statistics import median
from unittest.mock import patch
import numpy as np
from PIL import Image
from glyph_core import unpack_mask,memoized_paths,next_ink_columns,distinct_spellings
from chat_native import colour_mask,parts,signature
from chat_glyph_data import GLYPHS_06344,GLYPHS_06344_EXTENDED
from chat_glyphs import glyph_index
import item_glyphs as item
import xp_exact17 as xp


def reference_number(body,table,*,group_text=False):
    """Original XP numeric search, including vertically trimmed signatures."""
    if body.ndim!=2 or body.shape[0]!=9 or not 1<=body.shape[1]<=70:return None
    ink=body.any(0);end=len(ink)
    if not ink[0] or not ink[-1]:return None
    ends=np.flatnonzero(ink & ~np.r_[ink[1:],False])+1
    widths={int(shape.split('x')[1]) for shape,_ in table}
    following=next_ink_columns(ink)
    def paths(recurse,start):
        if start==end:return ('',)
        found=set()
        for stop in ends:
            stop=int(stop)
            if stop<=start or stop-start not in widths:continue
            labels=table.get(signature(body[:,start:stop]),())
            if not labels:continue
            nxt=following[stop]
            if stop<end and not 1<=nxt-stop<=4:continue
            for label in labels:
                for tail in recurse(recurse,nxt):
                    found.add(label+tail)
                    if len(found)>1:return tuple(sorted(found))
        return tuple(sorted(found))
    out=memoized_paths(paths,0)
    if len(out)!=1 or not 1<=len(out[0])<=7:return None
    if group_text:return out[0]
    if len(out[0])>1 and out[0][0]=='0':return None
    return int(out[0])


def reference_words(mask,index,*,ordered_widths=False,max_gap=3):
    """Original distinct-spelling packed word search."""
    if type(max_gap) is not int or max_gap not in (3,4):return ()
    if mask.ndim!=2 or mask.shape[0] not in (9,12) or not 1<=mask.shape[1]<=128:return ()
    ink=mask.any(0);end=len(ink)
    if not ink[0] or not ink[-1]:return ()
    widths=sorted(index) if ordered_widths else tuple(index)
    ends=ink & ~np.r_[ink[1:],False];following=next_ink_columns(ink)
    def paths(recurse,start):
        if start==end:return ('',)
        found=[]
        for width in widths:
            stop=start+width
            if stop>end:
                if ordered_widths:break
                continue
            if not ends[stop-1]:continue
            nxt=following[stop]
            if stop<end and not 1<=nxt-stop<=max_gap:continue
            labels=index[width].get(np.packbits(mask[:,start:stop]).tobytes(),())
            if not labels:continue
            tails=recurse(recurse,nxt)
            for label in labels:
                for tail in tails:
                    candidate=label+tail
                    if candidate not in found:found.append(candidate)
                    if len(found)>1:return tuple(found)
        return tuple(found)
    return memoized_paths(paths,0)


def reference_descenders(threshold):
    index={}
    for width,shapes in item.glyph_index(threshold).items():
        for bits,labels in shapes.items():
            mask=unpack_mask(bits,9,width)
            key=np.packbits(np.pad(mask,((0,3),(0,0)))).tobytes()
            index.setdefault(width,{}).setdefault(key,set()).update(labels)
    for label,variants in item.DESCENDER_GLYPHS.get(threshold,{}).items():
        for width,bits in variants:
            index.setdefault(width,{}).setdefault(bytes.fromhex(bits),set()).add(label)
    return index


def measure(reference,optimized,cases,iterations):
    if cases<1:raise ValueError('Empty benchmark cohort')
    if reference()!=optimized():raise AssertionError('Recognition or index parity changed')
    samples=[[],[]]
    for repeat in range(5):
        for mode in ((0,1) if repeat%2==0 else (1,0)):
            fn=(reference,optimized)[mode];start=time.perf_counter_ns()
            for _ in range(iterations):fn()
            samples[mode].append((time.perf_counter_ns()-start)/1000/(iterations*cases))
    a,b=map(median,samples)
    return dict(cases=cases,identical=True,reference_us=round(a,3),optimized_us=round(b,3),
                iterations=iterations,repeats=5)


def archive_rows(path):
    with Path(path).open('rb') as source:
        source.seek(0,2)
        if source.tell()>128*1024*1024:raise ValueError('Oversized evidence archive')
        source.seek(0);digest=hashlib.file_digest(source,'sha256').hexdigest();source.seek(0)
        with zipfile.ZipFile(source) as z:
            members=z.infolist()
            if len(members)>4096 or len({m.filename for m in members})!=len(members):
                raise ValueError('Duplicate or excessive members')
            crops=[m for m in members if re.fullmatch(r'row-[0-9]{2,6}/raw\.png',m.filename)]
            if len(crops)>256:raise ValueError('Too many raw crops')
            rows=[]
            for m in sorted(crops,key=lambda x:x.filename):
                if m.file_size>4*1024*1024:raise ValueError('Oversized PNG')
                with z.open(m) as stream:raw=stream.read(4*1024*1024+1)
                if len(raw)>4*1024*1024:raise ValueError('Oversized PNG')
                with Image.open(io.BytesIO(raw)) as img:
                    w,h=img.size
                    if img.format!='PNG' or img.mode!='RGB' or not 11<=h<=40 or not 30<=w<=2048:
                        raise ValueError('Unsupported raw crop')
                    rows.append(np.asarray(img).copy())
    return rows,digest


def benchmark(paths=(),iterations=20):
    if type(iterations) is not int or not 1<=iterations<=500:raise ValueError('Invalid iterations')
    words=[(unpack_mask(bytes.fromhex(bits),h,w),glyph_index(h))
           for _,_,_,h,w,lo,hi in (*GLYPHS_06344,*GLYPHS_06344_EXTENDED)
           if h in (9,12) for bits in (lo,hi)]
    def cold_index():
        item.descender_index.cache_clear()
        return [item.descender_index(t) for t in (230,250)]
    out=dict(scope=__doc__,word_search=measure(lambda:[reference_words(*a,ordered_widths=True) for a in words],
            lambda:[distinct_spellings(*a,ordered_widths=True) for a in words],len(words),iterations),
            descender_cold_build=measure(lambda:[reference_descenders(t) for t in (230,250)],cold_index,2,iterations))
    if not paths:return out
    rows=[];sources=[]
    for path in paths:
        found,digest=archive_rows(path);rows.extend(found);sources.append(dict(sha256=digest,rows=len(found)))
    fields=[]
    for row in rows:
        for t in (235,245):
            mask=colour_mask(row,'xp',t);ys=np.flatnonzero(mask.any(1));spans=parts(mask,5)
            if len(ys) and ys[-1]-ys[0]+1==12 and len(spans)==8:
                for j in (3,6):
                    a,b=spans[j];fields.append((mask[ys[0]:ys[0]+12,a:b],xp.digits(t)))
    optimized_number=xp.number
    def read_fields(reader):
        with patch('xp_exact17.number',reader):return [xp.grouped_number(*args) for args in fields]
    def read_rows(reader):
        with patch('xp_exact17.number',reader):return [xp.recognise_fallback(row) for row in rows]
    current_fields=lambda:read_fields(optimized_number)
    original_fields=lambda:read_fields(reference_number)
    current_rows=lambda:read_rows(optimized_number)
    original_rows=lambda:read_rows(reference_number)
    out.update(sources=sources,numeric_fields=measure(original_fields,current_fields,len(fields),iterations),
               full_xp_fallback=measure(original_rows,current_rows,len(rows),iterations))
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archives',nargs='*');p.add_argument('--iterations',type=int,default=20)
    args=p.parse_args();print(json.dumps(benchmark(args.archives,args.iterations),indent=2))
