"""Release retention only removes superseded, published experimental downloads."""
import unittest
from unittest.mock import patch
from release_retention import plan,run

def release(n,*,pre=True,draft=False,tag=None,ready=True):
    tag=tag or f'v0.63.{n}-experimental'
    name='L2_Legacy_Tracker_'+tag.removesuffix('-experimental')+'_Windows_x64_Portable.zip'
    return dict(id=n,tag_name=tag,prerelease=pre,draft=draft,published_at=None if draft else '2026-12-04T00:00:00Z',
        assets=[dict(name=name,size=1000,state='uploaded'),dict(name=name+'.sha256',size=100,state='uploaded')] if ready else [])

class ReleaseRetentionTests(unittest.TestCase):
    def test_numeric_order_across_pages_and_stable_draft_protection(self):
        pages=[[release(9),release(10),release(100,pre=False,tag='v0.59.2'),release(99,draft=True)],
               [release(12),release(11),release(8),release(7,tag='v0.63.7-preview')]]
        result=plan(pages,'v0.63.12-experimental')
        self.assertEqual([r['id'] for r in result['keep']],[12,11,10])
        self.assertEqual([r['id'] for r in result['remove']],[8,9])
    def test_latest_three_already_retained(self):
        self.assertEqual(plan([[release(42),release(44),release(43)]],'v0.63.44-experimental')['remove'],[])
    def test_unsafe_inventory_fails_closed(self):
        for rows in ([release(44,ready=False),release(43),release(42),release(41)],
                     [release(44),release(43,ready=False),release(42),release(41)],
                     [release(44),release(44)], [release(45),release(44)],
                     [release(44,draft=True),release(43)]):
            with self.subTest(rows=rows),self.assertRaises(ValueError):plan([rows],'v0.63.44-experimental')
    def test_dry_run_and_explicit_release_only_delete(self):
        records=[release(n) for n in range(41,45)]
        target='v0.63.44-experimental'
        with patch('release_retention.inventory',return_value=[records]),patch('release_retention.subprocess.run') as mutate:
            run('owner/repo',target)
            mutate.assert_not_called()
        with patch('release_retention.inventory',side_effect=[[records],[records],[records[1:]]]),patch('release_retention.gh_json',return_value=records[0]),patch('release_retention.subprocess.run') as mutate:
            run('owner/repo',target,apply=True)
            mutate.assert_called_once_with(['gh','api','--method','DELETE','repos/owner/repo/releases/41'],check=True)
    def test_revalidation_blocks_mutation_when_release_changes(self):
        records=[release(n) for n in range(41,45)]
        with patch('release_retention.inventory',return_value=[records]),patch('release_retention.gh_json',return_value=release(41,pre=False)),patch('release_retention.subprocess.run') as mutate:
            with self.assertRaises(ValueError):run('owner/repo','v0.63.44-experimental',apply=True)
            mutate.assert_not_called()
