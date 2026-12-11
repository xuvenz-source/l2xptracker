"""Static packaging gate. No imports or execution from the candidate wheel."""
import argparse
import ast
import hashlib
import json
from email.parser import BytesParser
from pathlib import Path,PurePosixPath
import zipfile

NAME='windows_capture-2.0.1-cp39-abi3-win_amd64.whl'
SHA256='209c2318e2168802b9afd1005e99499639e8835e71a1e188a3ddc77c7ccc3f04'
MAX_BYTES=8*1024*1024
DIST='windows_capture-2.0.1.dist-info/'


def inspect_wheel(path):
    path=Path(path)
    if path.name!=NAME or not 0<path.stat().st_size<=MAX_BYTES:
        raise ValueError('Unexpected wheel name or size')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA256:
        raise ValueError('Wheel SHA-256 mismatch')
    with zipfile.ZipFile(path) as z:
        entries=z.infolist();names=[i.orig_filename for i in entries]
        if len(entries)>200 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in entries)>MAX_BYTES:
            raise ValueError('Unexpected archive layout or size')
        for entry,name in zip(entries,names):
            if name!=entry.filename:raise ValueError('Normalized archive path')
            p=PurePosixPath(name)
            if p.is_absolute() or any(part in ('','.','..') for part in name.rstrip('/').split('/')) or '\\' in name or ':' in name:
                raise ValueError('Unsafe archive path')
            if not name.startswith(('windows_capture/',DIST)):
                raise ValueError('Unexpected top-level wheel member')
        meta=BytesParser().parsebytes(z.read(DIST+'METADATA'))
        tags=BytesParser().parsebytes(z.read(DIST+'WHEEL')).get_all('Tag',[])
        if meta['Name'].replace('_','-').lower()!='windows-capture' or meta['Version']!='2.0.1':
            raise ValueError('Unexpected distribution metadata')
        if tags!=['cp39-abi3-win_amd64']:raise ValueError('Unexpected wheel tags')
        tree=ast.parse(z.read('windows_capture/__init__.py'))
        classes={n.name:n for n in tree.body if isinstance(n,ast.ClassDef)}
        methods=lambda cls:{n.name:n for n in classes[cls].body if isinstance(n,ast.FunctionDef)}
        capture=methods('WindowsCapture')
        args={a.arg for a in capture['__init__'].args.args+capture['__init__'].args.kwonlyargs}
        if not {'window_hwnd','cursor_capture'}<=args or not {'event','start_free_threaded'}<=capture.keys():
            raise ValueError('Capture wrapper API mismatch')
        if not {'is_finished','stop'}<=methods('CaptureControl').keys():
            raise ValueError('Capture control API mismatch')
        if 'stop' not in methods('InternalCaptureControl'):
            raise ValueError('Internal control API mismatch')
        frame_args={a.arg for a in methods('Frame')['__init__'].args.args}
        if not {'frame_buffer','timespan'}<=frame_args:
            raise ValueError('Capture frame API mismatch')
        native=[n for n in names if n.startswith('windows_capture/') and n.endswith('.pyd')]
        if len(native)!=1:raise ValueError('Unexpected native module layout')
        notices=[n for n in names if any(part.lower().startswith(('license','notice','copying')) for part in PurePosixPath(n).parts)]
        return dict(schema=1,sha256=SHA256,wheel=NAME,tags=tags,
                    requires_dist=meta.get_all('Requires-Dist',[]),
                    license=meta.get('License-Expression') or meta.get('License'),
                    notices=notices,native_members=native,wrapper_api='matched',
                    scope='Static archive inspection only; not native execution, provenance or security certification.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wheel',type=Path);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    report=inspect_wheel(args.wheel)
    args.output.write_text(json.dumps(report,indent=2),encoding='utf-8')


if __name__=='__main__':main()
