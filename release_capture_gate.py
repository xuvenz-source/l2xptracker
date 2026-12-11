"""Validate the native research capability of the actual portable archive.

The release job must not publish a desktop-only ZIP under a native-enabled
version. A successful report does not establish game compatibility or
redistribution clearance.
"""
import argparse
import hashlib
import json
from pathlib import PurePosixPath
from zipfile import ZipFile
from run_capture_smoke import CHECKS, MAX_REPORT
from version import APP_NAME

MIT_SHA256='e11eff681f6f0eb76dbea5787b100d646e4eb5d711e50cb5c9032595f6ca6a68'
NATIVE=APP_NAME+'/_internal/windows_capture/windows_capture.pyd'
NOTICE=APP_NAME+'/Third-party notices/windows-capture/LICENCE'
REPORT=APP_NAME+'/Native capture self-test.json'
SMOKE=APP_NAME+'/Build self-test.json'


def validate_capture_package(path, version, *, required):
    with ZipFile(path) as z:
        names=z.namelist()
        if len({name.casefold() for name in names})!=len(names):
            raise ValueError('Ambiguous portable archive members')
        def read_small(name, maximum=MAX_REPORT):
            if z.getinfo(name).file_size>maximum:
                raise ValueError('Oversized release evidence')
            return z.read(name)
        if not required:
            if NATIVE in names or REPORT in names:
                raise ValueError('Unexpected native capture payload in disabled package')
            return
        for name in names:
            for part in PurePosixPath(name).parts:
                part=part.casefold()
                if part=='cv2' or part.startswith(('cv2.','opencv','ffmpeg','avcodec',
                                                   'avformat','avutil','swscale','swresample')):
                    raise ValueError('Unexpected video dependency')
        if z.getinfo(NATIVE).file_size!=534016:
            raise ValueError('Unexpected native capture binary size')
        if hashlib.sha256(read_small(NOTICE)).hexdigest()!=MIT_SHA256:
            raise ValueError('Missing or changed original MIT notice')
        native=json.loads(read_small(REPORT))
        if (native.get('passed') is not True or native.get('status')!='passed'
                or set(native.get('checks',{}))!=set(CHECKS)
                or not all(native['checks'][key] is True for key in CHECKS)):
            raise ValueError('Native capture self-test did not pass')
        app=json.loads(read_small(SMOKE))
        if (app.get('ok') is not True or app.get('app_version')!=version
                or app.get('channel')!='experimental'):
            raise ValueError('Portable tracker self-test identity mismatch')


def main():
    from version import BUILD_CHANNEL
    import version as config
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive')
    p.add_argument('version')
    args=p.parse_args()
    if args.version!=config.VERSION or BUILD_CHANNEL!='experimental':
        raise ValueError('Unexpected experimental publication version')
    validate_capture_package(args.archive,args.version,
                             required=getattr(config,'NATIVE_CAPTURE_RESEARCH',False))
    print('Experimental capture package capability verified')


if __name__=='__main__':main()
