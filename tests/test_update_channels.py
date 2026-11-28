import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from preferences import load_update_channel,save_update_channel,save_auto_update,load_auto_update
from updater import release_info,check_release,switch_install,REPO
from test_updater import release,install
import test_auto_update
from version import VERSION

def experimental(version):
    r=release(version);r['tag_name']+='-experimental';r['prerelease']=True
    for a in r['assets']:a['browser_download_url']=a['browser_download_url'].replace('/v'+version+'/','/v'+version+'-experimental/')
    return r

class UpdateChannelTests(unittest.TestCase):
    def test_default_and_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prefs.json'
            self.assertEqual(load_update_channel(p),'stable')
            save_auto_update(False,p);save_update_channel('experimental',p)
            self.assertEqual(load_update_channel(p),'experimental');self.assertFalse(load_auto_update(p))
            with self.assertRaises(ValueError):save_update_channel('other',p)
    def test_isolation(self):
        r=experimental('0.61.2')
        self.assertIsNone(release_info(r,current='0.61',installed_channel='stable'))
        info=release_info(r,current='0.61',channel='experimental',installed_channel='stable')
        self.assertTrue(info['switching']);self.assertNotIn('delta',info)
        self.assertIsNone(release_info(release('0.62'),channel='experimental'))
        self.assertIsNone(release_info(dict(r,draft=True),channel='experimental'))
        self.assertIsNone(release_info(r,current='0.61.2',channel='experimental',installed_channel='experimental'))
    def test_return_to_stable(self):
        info=release_info(release('0.61'),current='0.61.2',channel='stable',installed_channel='experimental')
        self.assertTrue(info['switching']);self.assertNotIn('delta',info)
        self.assertIsNone(release_info(release('0.59.2'),current='0.61.2',installed_channel='experimental'))
    def test_confirm_switch_not_automatic(self):
        u=test_auto_update.AutoUpdateTests().ui();u.available={'version':'0.61.2','channel':'experimental','switching':True}
        u.maybe_auto_install();u.begin_install.assert_not_called()
    def test_experimental_feed_numeric_and_draft_filter(self):
        data=[experimental('0.62'),experimental('0.100'),dict(experimental('0.101'),draft=True),release('0.200')]
        with patch('updater.BUILD_CHANNEL','stable'),patch('updater.load_update_channel',return_value='experimental'),patch('updater.small',return_value=json.dumps(data).encode()):
            self.assertEqual(check_release()['version'],'0.100')
    def test_downgrade_requires_channel_and_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve();old=p/'old';staging=p/'.l2tracker-update-x'
            from version import APP_NAME
            new=staging/APP_NAME;install(old,'0.61.2');install(new,'0.61')
            from updater import install_manifest
            from version import MARKER
            (new/'Build self-test.json').write_text(json.dumps(dict(ok=True,app_version='0.61',channel='stable')))
            (new/MARKER).write_text(json.dumps(install_manifest(new,'0.61')))
            with patch('updater.VERSION','0.61.2'),patch('updater.BUILD_CHANNEL','experimental'),patch('updater.load_update_channel',return_value='experimental'):
                with self.assertRaises(ValueError):switch_install(old,staging,'0.61',launch=lambda r:None,channel='stable')
            with patch('updater.VERSION','0.61.2'),patch('updater.BUILD_CHANNEL','experimental'),patch('updater.load_update_channel',return_value='stable'):
                backup=switch_install(old,staging,'0.61',launch=lambda r:None,channel='stable')
            self.assertTrue(backup.exists())
