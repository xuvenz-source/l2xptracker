"""Source-digest field replay, with the six control amounts never trained."""
import unittest
from adena_digits_1149 import TRAINING,INTERVALS,masks,observations
from adena_digits_1053 import index,decode

CONTROLS=(
    (28,256,20,"f1f0e190100902009e3e103233012160121c0233f9e1e0","71f0e090100902009e3e103233012160121c0232f9c1c0","3672b93cd8eeeb284c675d624f1d7bf2a45282b70a8b01aef7e0ec519b4696fc"),
    (29,460,19,"0871c31048a408a4f91891a3fa144242884cd208f1c0","0871c31048a408a4f91891a3fa14424288449208e1c0","2adf0fedb292b4ee0a79d07c9ec2355455d66fcad3a7115f56000e99ae490b2e"),
    (31,177,21,"21f9ff004048040440202202021010108101041818f08080","21f9ff004048040440202202021010108101041808f08080","41b0725a8afe12fde2f3b52537bd9ec48479a26588fcf81479145b6eb0511b34"),
    (34,291,18,"70f08264e09088242211888c3e26008b0042f8e3c0","70e08244e0908824221108883e26000b0042f8e3c0","2b21bdf9adb9746f0ab802a25a1c286d8f4f8a51413ff6999fc52b9a784d5dce"),
    (35,335,19,"f1e3e1024020481831e183061020420408c182f1e380","70e3e1024020481831e0810610204204088102f1e380","9ffc6d3d6e9de21ebc8839c07ba522252a8cfad7b8e20973135f429bd1c449e0"),
    (36,316,20,"f040e09c10084203043e18423084210842118432f1e1e0","7040e09c10084203043e08423084210842110412f1e1c0","d61b072f28e54592bb1fe119a111dd79789e47f23cb20c0e98a99a0bf5a96870"),
)


class Adena1149CoverageTests(unittest.TestCase):
    def test_training_records_are_exact_and_cover_all_ten_labels(self):
        records=list(observations())
        self.assertEqual(len(records),18)
        self.assertEqual(len({r for _,r in records}),12)
        self.assertEqual({r[0] for _,r in records},set('0123456789'))
        self.assertEqual({i for i,_ in records},set(INTERVALS))
        self.assertFalse({i for i,_ in records}&{r[0] for r in CONTROLS})
        old=index(False)[2];new=index(True)[2]
        before=sum(map(len,old.values()));after=sum(map(len,new.values()))
        self.assertGreaterEqual(after,before)
        print('1149 Adena inventory',before,after)

    def test_train_and_reserved_fields_preserve_existing_correct_readings(self):
        for cohort,rows in (('training',TRAINING),('control',CONTROLS)):
            for row in rows:
                old=decode(*masks(row),expanded=False)
                new=decode(*masks(row),expanded=True)
                self.assertIn(old[0],(None,row[1]))
                self.assertIn(new[0],(None,row[1]))
                if old[0] is not None:self.assertEqual(new[0],old[0])
                print('1149 Adena replay',cohort,row[0],row[1],old,new)

    def test_field_checksum_is_mandatory(self):
        row=list(TRAINING[0]);row[3]='00'+row[3][2:]
        with self.assertRaisesRegex(ValueError,'digest'):masks(row)
