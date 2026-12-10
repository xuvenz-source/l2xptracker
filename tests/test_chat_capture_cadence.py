import unittest
from chat_capture_cadence import capture_interval,remaining_wait,BASE_INTERVAL,SHORT_INTERVAL


class CaptureCadenceTests(unittest.TestCase):
    def test_short_confirmed_panels_use_faster_cadence(self):
        for rows in (3,5,8):
            for backlog in (0,1):
                self.assertEqual(capture_interval(rows,configured=True,confirmed=True,clipped=False,backlog=backlog),SHORT_INTERVAL)

    def test_uncertain_or_busy_capture_retains_base_cadence(self):
        for rows,configured,confirmed,clipped,backlog in (
                (2,True,True,False,0),(9,True,True,False,0),
                (5,False,True,False,0),(5,True,False,False,0),
                (5,True,True,True,0),(5,True,True,False,2),
                (5,True,True,False,-1)):
            self.assertEqual(capture_interval(rows,configured=configured,confirmed=confirmed,
                clipped=clipped,backlog=backlog),BASE_INTERVAL)

    def test_wait_accounts_for_work_and_never_goes_negative(self):
        self.assertAlmostEqual(remaining_wait(SHORT_INTERVAL,.01),SHORT_INTERVAL-.01)
        self.assertEqual(remaining_wait(SHORT_INTERVAL,.04),0)
        self.assertEqual(remaining_wait(BASE_INTERVAL,-.01),BASE_INTERVAL)


if __name__=='__main__':unittest.main()
