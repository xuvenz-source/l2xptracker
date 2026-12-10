"""Export exact, digest-bound reviewed chat foregrounds from local diagnostics.

This is a fixture-generation utility, not a trainer or recognizer. Row
numbers and profiles are explicitly selected by the reviewer. No OCR
strings, candidate names, screenshots or raw RGB are written.
"""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile
import zlib

import numpy as np
from PIL import Image

from paired_glyphs import THRESHOLDS
from chat_native import colour_mask,green_mask_reader
from glyph_core import ink_bounds

MAX_ARCHIVE=128*1024*1024
MAX_MEMBER=2*1024*1024


def _member(z,name):
    # Reject duplicate and oversized entries rather than let zipfile's
    # last-entry behaviour select the image for a reviewer.
    found=[i for i in z.infolist() if i.filename==name]
    if len(found)!=1 or not 0<found[0].file_size<=MAX_MEMBER:
        raise ValueError('Missing, duplicate or oversized evidence member')
    return z.read(found[0])


def extract_row(z,folder,profile):
    if not isinstance(folder,str) or not re.fullmatch(r'row-[0-9]{2,4}',folder):
        raise ValueError('Invalid row folder')
    if profile not in ('item','adena','xp','consumable'):raise ValueError('Unsupported profile')
    with Image.open(io.BytesIO(_member(z,folder+'/raw.png'))) as img:
        if img.format!='PNG' or not 11<=img.height<=40 or not 30<=img.width<=2048:
            raise ValueError('Unsupported row image geometry')
        row=np.asarray(img.convert('RGB'))
    if profile=='item':
        reader=green_mask_reader(row)
        masks=[reader(t) for t in THRESHOLDS[profile]]
    else:
        masks=[colour_mask(row,'shot' if profile=='consumable' else profile,t)
               for t in THRESHOLDS[profile]]
    a,b=masks
    if np.any(b&~a):raise ValueError('Non-nested foreground')
    bounds=ink_bounds(a)
    if bounds is None or bounds!=ink_bounds(b):raise ValueError('Unaligned foreground')
    top,bottom,left,right=bounds
    if top==0 or left==0 or right==row.shape[1]:raise ValueError('Clipped foreground')
    h,w=bottom-top,right-left
    if h not in (9,12) or not 1<=w<=2048:raise ValueError('Unsupported native baseline')
    packed=[np.packbits(m[top:bottom,left:right]).tobytes() for m in masks]
    return dict(folder=folder,profile=profile,thresholds=list(THRESHOLDS[profile]),
                row_shape=list(row.shape),bounds=list(bounds),height=h,width=w,
                bottom_edge=bottom==row.shape[0],
                sha256=[hashlib.sha256(raw).hexdigest() for raw in packed],
                encoded=[base64.b64encode(zlib.compress(raw)).decode('ascii') for raw in packed])


def extract(path,expected_sha256,selections):
    selections=list(selections)
    if not 1<=len(selections)<=256 or len(set(selections))!=len(selections):
        raise ValueError('Invalid evidence selection')
    if not isinstance(expected_sha256,str) or not re.fullmatch('[0-9a-f]{64}',expected_sha256):
        raise ValueError('Expected archive SHA-256 required')
    with Path(path).open('rb') as stream:
        stream.seek(0,2)
        if not 0<stream.tell()<=MAX_ARCHIVE:raise ValueError('Unsupported archive size')
        stream.seek(0);digest=hashlib.file_digest(stream,'sha256').hexdigest()
        if digest!=expected_sha256:raise ValueError('Archive digest mismatch')
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            rows=[extract_row(z,folder,profile) for folder,profile in selections]
        stream.seek(0)
        if hashlib.file_digest(stream,'sha256').hexdigest()!=digest:
            raise ValueError('Archive changed during extraction')
    return dict(schema=1,archive_sha256=digest,rows=rows,
                scope='Exact foreground fixture extraction only; no verified text labels, training or acceptance.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive');p.add_argument('--sha256',required=True)
    p.add_argument('--row',action='append',nargs=2,metavar=('FOLDER','PROFILE'),required=True)
    a=p.parse_args()
    print(json.dumps(extract(a.archive,a.sha256,[tuple(v) for v in a.row]),indent=2))


if __name__=='__main__':main()
