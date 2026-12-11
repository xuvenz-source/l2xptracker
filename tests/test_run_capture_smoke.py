import json
import subprocess
import unittest
from unittest.mock import Mock
from run_capture_smoke import CHECKS,TIMEOUT,validate_result,run_smoke


def report(**overrides):
    data=dict.fromkeys(CHECKS,True)
    data.update(passed=True,private='not returned')
    data.update(overrides)
    return json.dumps(data).encode()


class NativeSmokeRunnerTests(unittest.TestCase):
    def test_pass_requires_all_exact_checks_and_successful_exit(self):
        result=validate_result(report(),0)
        self.assertTrue(result['passed'])
        self.assertEqual(result['status'],'passed')
        self.assertNotIn('private',result)
        self.assertEqual(validate_result(report(),1)['status'],'process_failed')
        self.assertEqual(validate_result(report(covered_exact=False),0)['status'],'invalid_report')
        self.assertEqual(validate_result(report(covered_exact=False,passed=False),1)['status'],'checks_failed')

    def test_malformed_report_and_oversize_rejected(self):
        for raw in (b'{}',b'null',b'not json',b' '*20000,report(covered_exact=1)):
            with self.subTest(raw=raw[:30]):
                self.assertEqual(validate_result(raw,0)['status'],'invalid_report')

    def test_timeout_crash_and_start_error_are_safe_fixed_labels(self):
        for error,status in ((subprocess.TimeoutExpired('private',TIMEOUT),'timeout'),
                             (OSError('private'),'start_failed')):
            self.assertEqual(run_smoke(runner=Mock(side_effect=error)),dict(passed=False,status=status,checks={}))
        runner=Mock(return_value=subprocess.CompletedProcess([],3,b'private',b'private'))
        self.assertEqual(run_smoke(runner=runner)['status'],'process_failed')
        self.assertEqual(runner.call_args.kwargs['timeout'],TIMEOUT)

    def test_explicit_child_report_consumed_without_native_execution(self):
        runner=Mock(return_value=subprocess.CompletedProcess([],0,report(),b'private'))
        self.assertTrue(run_smoke(runner=runner)['passed'])
        args=runner.call_args.args[0]
        self.assertIn('-E',args)
        self.assertIn('-s',args)
        self.assertTrue(args[-1].endswith('smoke_window_capture.py'))


if __name__=='__main__':unittest.main()
