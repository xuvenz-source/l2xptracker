import unittest
from build_portable import validate_smoke_report

class PortableCandidateReportTests(unittest.TestCase):
    def test_current_experimental_report_requires_reviewed_indexes(self):
        report=dict(ok=True,app_version='0.63.55',channel='experimental',reviewed_indexes=True,composition_indexes=True)
        validate_smoke_report(report,0,'0.63.55','experimental')
        for value in (False,None,1,'true'):
            with self.subTest(value=value),self.assertRaisesRegex(RuntimeError,'reviewed glyph'):
                validate_smoke_report(dict(report,reviewed_indexes=value),0,'0.63.55','experimental')

    def test_native_composition_is_required_in_current_experimental_builder(self):
        report=dict(ok=True,app_version='0.63.59',channel='experimental',reviewed_indexes=True,composition_indexes=True)
        validate_smoke_report(report,0,'0.63.59','experimental')
        for value in (False,None,1,'true'):
            with self.assertRaisesRegex(RuntimeError,'native composition'):
                validate_smoke_report(dict(report,composition_indexes=value),0,'0.63.59','experimental')
        del report['composition_indexes']
        with self.assertRaisesRegex(RuntimeError,'native composition'):
            validate_smoke_report(report,0,'0.63.59','experimental')

    def test_version_channel_mismatch_cannot_be_packaged(self):
        report=dict(ok=True,app_version='0.63.55',channel='experimental',reviewed_indexes=True,composition_indexes=True)
        for expected_version,expected_channel in (('0.63.54','experimental'),('0.63.55','stable')):
            with self.assertRaisesRegex(RuntimeError,'version/channel'):
                validate_smoke_report(report,0,expected_version,expected_channel)

    def test_error_exit_or_malformed_success_is_rejected(self):
        report=dict(ok=True,app_version='0.63.55',channel='experimental',reviewed_indexes=True,composition_indexes=True)
        for value,code in ((report,1),(None,0),([],0),({},0),(dict(report,ok='true'),0),(dict(report,ok=1),0)):
            with self.assertRaisesRegex(RuntimeError,'failed self-test'):
                validate_smoke_report(value,code,'0.63.55','experimental')

    def test_stable_report_does_not_require_experimental_indexes(self):
        validate_smoke_report(dict(ok=True,app_version='0.63.55',channel='stable'),0,'0.63.55','stable')
