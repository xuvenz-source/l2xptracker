import unittest
from unittest.mock import patch
from release_retention import plan,execute

def release(n,ident=None,**changes):
    tag=f'v0.63.{n}-experimental'
    name=f'L2_Legacy_Tracker_v0.63.{n}_Windows_x64_Portable.zip'
    return dict(dict(id=ident or n,tag_name=tag,draft=False,prerelease=True,
                     assets=[dict(name=name,state='uploaded',size=1000),
                             dict(name=name+'.sha256',state='uploaded',size=100)]),**changes)

class RetentionTests(unittest.TestCase):
    def test_numeric_order_across_pages_and_other_channels(self):
        stable=release(90,tag_name='v0.59.2',prerelease=False)
        draft=release(91,draft=True)
        other=release(92,tag_name='v0.63.92-beta')
        wrong_flag=release(93,prerelease=False)
        keep,remove=plan([[release(9),stable,release(11),draft],[release(10),other,release(8),wrong_flag]])
        self.assertEqual([r['id'] for r in keep],[11,10,9])
        self.assertEqual([r['id'] for r in remove],[8])

    def test_incomplete_retained_assets_abort(self):
        with self.assertRaisesRegex(ValueError,'portable assets'):
            plan([[release(1),release(2),release(3),release(4,assets=[])]])

    def test_duplicate_release_identity_aborts(self):
        for duplicate in (release(4,ident=3),release(3,ident=4)):
            with self.assertRaisesRegex(ValueError,'Ambiguous'):
                plan([[release(3),duplicate]])

    def test_fewer_than_three_never_pruned(self):
        self.assertEqual(plan([[release(1),release(2)]])[1],[])

    def test_dry_run_has_no_delete(self):
        with patch('release_retention.api',return_value=[[release(n) for n in range(1,5)]]) as api:
            execute('owner/repo')
            api.assert_called_once()

    def test_delete_only_release_ids_and_verify_final_inventory(self):
        data=[release(n) for n in range(1,6)]
        with patch('release_retention.api',side_effect=[ [data],data[0],None,data[1],None,[data[2:]] ]) as api:
            execute('owner/repo',True)
        deletes=[c.args for c in api.call_args_list if '--method' in c.args]
        self.assertEqual(deletes,[('owner/repo','releases/1','--method','DELETE'),('owner/repo','releases/2','--method','DELETE')])

    def test_reclassified_release_is_never_deleted(self):
        data=[release(n) for n in range(1,5)]
        with patch('release_retention.api',side_effect=[[data],release(1,prerelease=False)]) as api:
            with self.assertRaisesRegex(ValueError,'changed'):execute('owner/repo',True)
            self.assertEqual(api.call_count,2)
