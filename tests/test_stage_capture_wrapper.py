import tempfile
import unittest
from pathlib import Path
from stage_capture_wrapper import without_image_export,verify_no_opencv

SOURCE = """import cv2
import numpy
class Frame:
    def save_as_image(self,path):
        cv2.imwrite(path,self.frame_buffer)
    def other(self):
        return numpy.zeros(1)
class DxgiDuplicationFrame:
    def save_as_image(self,path):
        cv2.imwrite(path,self.to_bgr())
"""


class CaptureWrapperTests(unittest.TestCase):
    def test_only_export_methods_disabled(self):
        result=without_image_export(SOURCE)
        self.assertNotIn('import cv2',result)
        self.assertEqual(result.count('Image export disabled'),2)
        self.assertIn('return numpy.zeros(1)',result)
        compile(result,'wrapper','exec')

    def test_unexpected_reference_or_layout_rejected(self):
        for source in (SOURCE+'\ncv2.other()\n',SOURCE.replace('import cv2','import cv2 as cv'),
                       SOURCE.replace('class Frame:','class Other:')):
            with self.assertRaises(ValueError):without_image_export(source)

    def test_native_payload_exclusion(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'windows_capture.pyd').touch()
            verify_no_opencv(root)
            for name in ('cv2.pyd','opencv_videoio_ffmpeg510_64.dll','cv2'):
                path=root/name;path.touch()
                with self.assertRaises(RuntimeError):verify_no_opencv(root)
                path.unlink()


if __name__=='__main__':unittest.main()
