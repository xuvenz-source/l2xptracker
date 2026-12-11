"""Static, exact-wheel native dependency inventory for release review.

Do not import, extract executable members, or certify redistribution rights.
The output is evidence for a human review, not a license clearance.
"""
import argparse
import hashlib
import json
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
import stat
from zipfile import ZipFile

from audit_window_capture_wheel import inspect_wheel as inspect_capture

WHEELS = {
    'windows_capture-2.0.1-cp39-abi3-win_amd64.whl':
        ('windows-capture','2.0.1','cp39-abi3-win_amd64',
         '209c2318e2168802b9afd1005e99499639e8835e71a1e188a3ddc77c7ccc3f04'),
    'numpy-2.5.5-cp312-cp312-win_amd64.whl':
        ('numpy','2.5.5','cp312-cp312-win_amd64',
         '919eb420662b0b4ba34889df503f3d5329775b0c1d5f7e5f5af4fba8315b1e30'),
    'opencv_python-5.1.0.95-cp37-abi3-win_amd64.whl':
        ('opencv-python','5.1.0.95','cp37-abi3-win_amd64',
         'ab505983b1c1e21e89b5c43bf59cccc805b8aa7981f4385a17812efa63ceccb9'),
}
MAX_ARCHIVE = 128 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
MAX_NOTICE = 2 * 1024 * 1024


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inspect_distribution(path, spec):
    path = Path(path)
    name, version, tag, sha = spec
    if not 0 < path.stat().st_size <= MAX_ARCHIVE or digest(path) != sha:
        raise ValueError('Unexpected wheel identity')
    dist = name.replace('-','_')+'-'+version+'.dist-info/'
    with ZipFile(path) as z:
        entries = z.infolist()
        if len(entries)>20000 or sum(e.file_size for e in entries)>MAX_EXPANDED:
            raise ValueError('Wheel inventory exceeds bounds')
        seen=set()
        for e in entries:
            n=e.orig_filename
            if (e.filename!=n or n.casefold() in seen or
                    any(p in ('','.','..') for p in n.rstrip('/').split('/')) or
                    '\\' in n or ':' in n or stat.S_ISLNK(e.external_attr >> 16)):
                raise ValueError('Invalid wheel member')
            seen.add(n.casefold())
        for meta_name in (dist+'METADATA',dist+'WHEEL'):
            if z.getinfo(meta_name).file_size>MAX_NOTICE:
                raise ValueError('Oversized wheel metadata')
        meta=BytesParser().parsebytes(z.read(dist+'METADATA'))
        tags=BytesParser().parsebytes(z.read(dist+'WHEEL')).get_all('Tag',[])
        if (meta.get('Name','').lower().replace('_','-')!=name
                or meta.get('Version')!=version or tags!=[tag]):
            raise ValueError('Unexpected wheel metadata')
        notices=[];native=[]
        for e in entries:
            if e.is_dir():continue
            p=PurePosixPath(e.filename)
            if p.suffix.lower() in ('.dll','.pyd','.exe','.lib'):
                native.append(dict(path=e.filename,bytes=e.file_size))
            if any(s.lower().startswith(('license','licence','copying','notice','copyright'))
                   for s in p.parts):
                if not 0<e.file_size<=MAX_NOTICE:raise ValueError('Invalid notice size')
                raw=z.read(e)
                notices.append(dict(path=e.filename,bytes=len(raw),
                                    sha256=hashlib.sha256(raw).hexdigest()))
        if not notices or not native:raise ValueError('Missing notice or native payload')
        return dict(distribution=name,version=version,wheel=path.name,sha256=sha,
                    wheel_bytes=path.stat().st_size,expanded_bytes=sum(e.file_size for e in entries),
                    license_expression=meta.get('License-Expression'),
                    license_classifiers=[c for c in meta.get_all('Classifier',[]) if c.startswith('License ::')],
                    license_files=meta.get_all('License-File',[]),
                    requires_dist=meta.get_all('Requires-Dist',[]),
                    notices=notices,native_members=native)


def inspect_closure(folder):
    folder=Path(folder)
    if {p.name for p in folder.glob('*.whl')}!=set(WHEELS):
        raise ValueError('Unexpected dependency closure')
    reports=[inspect_distribution(folder/name,spec) for name,spec in WHEELS.items()]
    inspect_capture(folder/next(iter(WHEELS)))
    return dict(schema=1,scope='Exact wheel metadata and inventory only; redistribution and native safety not cleared.',
                distributions=reports)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    args.output.write_text(json.dumps(inspect_closure(args.folder),indent=2),encoding='utf-8')


if __name__=='__main__':main()
