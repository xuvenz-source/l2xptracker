"""Developer-only process isolation for the native owned-window smoke test.

No automatic dependency installation or game capture. Run only after
reviewing the native dependency, on an interactive Windows desktop.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

CHECKS=('visible_exact','covered_exact','covered_changed_exact','restored_exact')
TIMEOUT=45
MAX_REPORT=16384


def validate_result(raw,returncode):
    try:
        if not isinstance(raw,bytes) or not 0<len(raw)<=MAX_REPORT:
            raise ValueError('Invalid report size')
        result=json.loads(raw)
        if not isinstance(result,dict):raise ValueError('Invalid report')
        checks={key:result[key] for key in CHECKS}
        if any(type(value) is not bool for value in checks.values()):
            raise ValueError('Invalid check type')
        if type(result.get('passed')) is not bool or result['passed']!=all(checks.values()):
            raise ValueError('Inconsistent check result')
    except (ValueError,KeyError,TypeError,UnicodeError):
        return dict(passed=False,status='invalid_report',checks={})
    if returncode not in (0,1) or (returncode==0)!=result['passed']:
        return dict(passed=False,status='process_failed',checks=checks)
    return dict(passed=result['passed'],status='passed' if result['passed'] else 'checks_failed',
                checks=checks)


def run_smoke(*,runner=subprocess.run):
    script=Path(__file__).resolve().with_name('smoke_window_capture.py')
    try:
        process=runner([sys.executable,'-E','-s',str(script)],cwd=script.parent,
                       capture_output=True,timeout=TIMEOUT,check=False)
    except subprocess.TimeoutExpired:
        return dict(passed=False,status='timeout',checks={})
    except OSError:
        return dict(passed=False,status='start_failed',checks={})
    # A child crash may have no valid report. Never include arbitrary
    # stdout/stderr in the final result or classify it as successful.
    if process.returncode not in (0,1):
        return dict(passed=False,status='process_failed',checks={})
    return validate_result(process.stdout,process.returncode)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reviewed-dependency',action='store_true',
                   help='Confirm the exact native wheel and dependencies were reviewed')
    args=p.parse_args()
    if os.name!='nt':p.error('Interactive Windows required')
    if not args.reviewed_dependency:p.error('Review the native dependency before executing the smoke test')
    result=run_smoke()
    print(json.dumps(dict(scope='Owned-window native smoke only; no game or reward validation.',**result),indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
