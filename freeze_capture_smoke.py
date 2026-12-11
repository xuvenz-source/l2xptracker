"""PR-only frozen owned-window capture experiment; never builds a release."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from run_capture_smoke import TIMEOUT, validate_result

ROOT = Path(__file__).resolve().parent
NAME = 'L2CaptureSmoke'
EXPECTED = {'windows-capture': '2.0.1', 'numpy': '2.5.5',
            'opencv-python': '5.1.0.95'}


def clean_environment(env):
    clean = dict(env)
    for key in tuple(clean):
        if key.upper() in ('PYTHONHOME', 'PYTHONPATH', 'VIRTUAL_ENV', 'PYTHONUSERBASE'):
            del clean[key]
    windows = Path(clean['WINDIR'])
    clean['PATH'] = str(windows / 'System32') + ';' + str(windows)
    return clean


def inventory(folder):
    files = [p for p in folder.rglob('*') if p.is_file()]
    return dict(files=len(files), bytes=sum(p.stat().st_size for p in files),
                native_bytes=sum(p.stat().st_size for p in files
                                 if p.suffix.lower() in ('.dll', '.pyd')))


def run_frozen(exe, cwd, *, runner=subprocess.run, env=None):
    try:
        process = runner([str(exe)], cwd=cwd,
                         env=clean_environment(os.environ if env is None else env),
                         capture_output=True, timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return dict(passed=False, status='timeout', checks={})
    except OSError:
        return dict(passed=False, status='start_failed', checks={})
    if process.returncode not in (0, 1):
        return dict(passed=False, status='process_failed', checks={})
    return validate_result(process.stdout, process.returncode)


def build_and_test():
    versions = {name: metadata.version(name) for name in EXPECTED}
    if versions != EXPECTED:
        raise RuntimeError('Native probe dependency versions changed')
    versions['PyInstaller'] = metadata.version('PyInstaller')
    with tempfile.TemporaryDirectory(prefix='L2FrozenCapture-') as tmp:
        work = Path(tmp).resolve()
        command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                   '--onedir', '--console', '--noupx', '--name', NAME,
                   '--distpath', str(work / 'dist'), '--workpath', str(work / 'build'),
                   '--specpath', str(work), '--paths', str(ROOT),
                   '--hidden-import', 'windows_capture',
                   str(ROOT / 'smoke_window_capture.py')]
        subprocess.run(command, cwd=ROOT, check=True, timeout=240)
        package = work / 'dist' / NAME
        # Run away from the source tree, with no interpreter/venv in PATH.
        isolated = work / 'isolated'
        isolated.mkdir()
        result = run_frozen(package / (NAME + '.exe'), isolated)
        return dict(scope='Frozen owned synthetic windows only; no game or reward validation.',
                    versions=versions, inventory=inventory(package), **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewed-dependency', action='store_true')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if os.name != 'nt' or not args.reviewed_dependency:
        parser.error('Reviewed dependency and interactive Windows required')
    result = build_and_test()
    args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
