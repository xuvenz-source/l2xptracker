"""Experimental direct updates retain the same-channel integrity boundary."""
import hashlib,json,shutil,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from test_updater import install
from test_update_channels import experimental
from version import APP_NAME,MARKER,zip_name
from updater import release_info,stage_update,install_manifest,REPO
from release_bases import select_bases
from delta import delta_name,build_delta,inventory,verified_archive

BASE='0.63.35'
TARGET='0.63.36'

def public(version,**kw):
    data=experimental(version)
    for a in data['assets']:a.update(size=100,state='uploaded')
    data.update(kw);return data

def offer():
    r=public(TARGET)
    r['assets'][0]['size']=10000000
    name=delta_name(BASE,TARGET)
    for n in (name,name+'.sha256'):
        r['assets'].append(dict(name=n,size=1000,state='uploaded',browser_download_url=f'https://github.com/{REPO}/releases/download/v{TARGET}-experimental/{n}'))
    return r

class ExperimentalDeltaTests(unittest.TestCase):
    def test_base_selection_is_channel_bounded_and_numeric(self):
        rows=[public('0.63.'+str(i)) for i in range(29,37)]
        rows.extend([public('0.63.35.1'),public('0.63.34',draft=True),
                     public('0.63.35',tag_name='v0.63.35',prerelease=False),
                     public('0.63.35',tag_name='v0.63.35-beta')])
        self.assertEqual(select_bases([rows],TARGET,channel='experimental'),
                         ['v0.63.35-experimental','v0.63.34-experimental','v0.63.33-experimental'])
        self.assertEqual(select_bases([rows],TARGET),['v0.63.35'])
        self.assertEqual(len(select_bases([rows],TARGET,limit=99,channel='experimental')),3)

    def test_only_exact_same_channel_patch_offered(self):
        r=offer()
        info=release_info(r,BASE,'experimental','experimental')
        self.assertEqual(info['delta']['name'],delta_name(BASE,TARGET))
        self.assertNotIn('delta',release_info(r,'0.63.34','experimental','experimental'))
        self.assertNotIn('delta',release_info(r,BASE,'experimental','stable'))
        r['assets'][-2]['size']=r['assets'][0]['size']
        self.assertNotIn('delta',release_info(r,BASE,'experimental','experimental'))

    def packages(self,d,old_channel='experimental',patch_channel='experimental'):
        old=d/'old';new=d/'new';wrong=d/'wrong'
        for root,version,channel in ((old,BASE,old_channel),(new,TARGET,'experimental'),(wrong,TARGET,patch_channel)):
            install(root,version)
            (root/'Build self-test.json').write_text(json.dumps(dict(ok=True,app_version=version,channel=channel)))
            (root/'ocr'/'same.dat').write_bytes(b'same'*2000)
            (root/'_internal'/'runtime.dll').write_bytes(b'unchanged runtime')
            (root/'diagnostics').mkdir()
            (root/MARKER).write_text(json.dumps(install_manifest(root,version)))
        patchfile=d/delta_name(BASE,TARGET)
        build_delta(old,wrong,BASE,TARGET,patchfile)
        full=d/zip_name(TARGET)
        with zipfile.ZipFile(full,'w') as z:
            for p in new.rglob('*'):
                if p.is_file() or p.is_dir():z.write(p,APP_NAME+'/'+p.relative_to(new).as_posix())
        return old,new,patchfile,full

    def stage_case(self,old_channel='experimental',patch_channel='experimental',tamper=False):
        with tempfile.TemporaryDirectory() as d:
            old,new,patchfile,full=self.packages(Path(d).resolve(),old_channel,patch_channel)
            if tamper:(old/'ocr'/'same.dat').write_bytes(b'changed')
            info=release_info(offer(),BASE,'experimental','experimental')
            calls=[]
            def file_for(url):return patchfile if 'Delta.zip' in url else full
            def small(url,limit):
                file=file_for(url)
                return (hashlib.sha256(file.read_bytes()).hexdigest()+'  '+file.name).encode()
            def download(url,dest,digest):
                file=file_for(url);calls.append(file.name)
                self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(),digest)
                shutil.copyfile(file,dest)
            with patch('updater.VERSION',BASE),patch('updater.BUILD_CHANNEL','experimental'),patch('updater.load_update_channel',return_value='experimental'),patch('updater.small',side_effect=small),patch('updater.download',side_effect=download),patch('updater.smoke_test') as smoke:
                staged=stage_update(info,old)
            smoke.assert_called_once()
            self.assertEqual(inventory(staged/APP_NAME),inventory(new))
            self.assertTrue((staged/APP_NAME/'diagnostics').is_dir())
            self.assertTrue(old.exists())
            return calls

    def test_valid_patch_does_not_download_full_package(self):
        self.assertEqual(self.stage_case(),[delta_name(BASE,TARGET)])

    def test_wrong_target_channel_falls_back_to_full(self):
        self.assertEqual(self.stage_case(patch_channel='stable'),[delta_name(BASE,TARGET),zip_name(TARGET)])

    def test_wrong_base_channel_never_downloads_patch(self):
        self.assertEqual(self.stage_case(old_channel='stable'),[zip_name(TARGET)])

    def test_changed_local_payload_falls_back_to_full(self):
        self.assertEqual(self.stage_case(tamper=True),[delta_name(BASE,TARGET),zip_name(TARGET)])

    def full_archive(self,root,path):
        with zipfile.ZipFile(path,'w') as z:
            for p in root.rglob('*'):
                z.write(p,APP_NAME+'/'+p.relative_to(root).as_posix())
        return path

    def test_verified_builder_emits_only_reconstructed_smaller_patch(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()
            old,new,_,full=self.packages(p)
            old_zip=self.full_archive(old,p/'base.zip')
            out=p/'verified.zip'
            report=verified_archive(old_zip,full,BASE,TARGET,out,'experimental')
            self.assertIsNotNone(report)
            self.assertLess(report['patch_bytes'],report['full_bytes'])
            self.assertEqual(report['patch_bytes'],out.stat().st_size)
            self.assertEqual(list(p.glob('.delta-*')),[])
            before=out.read_bytes()
            with self.assertRaises(FileExistsError):
                verified_archive(old_zip,full,BASE,TARGET,out,'experimental')
            self.assertEqual(out.read_bytes(),before)

    def test_failed_verification_never_exposes_partial_patch(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()
            old,new,_,full=self.packages(p)
            old_zip=self.full_archive(old,p/'base.zip')
            out=p/'verified.zip'
            with patch('delta.reconstruct',side_effect=ValueError('fixture')):
                with self.assertRaisesRegex(ValueError,'fixture'):
                    verified_archive(old_zip,full,BASE,TARGET,out,'experimental')
            self.assertFalse(out.exists())
            self.assertEqual(list(p.glob('.delta-*')),[])

    def test_wrong_channel_never_exposes_patch(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()
            old,new,_,full=self.packages(p,old_channel='stable')
            old_zip=self.full_archive(old,p/'base.zip')
            out=p/'verified.zip'
            with self.assertRaisesRegex(ValueError,'channel'):
                verified_archive(old_zip,full,BASE,TARGET,out,'experimental')
            self.assertFalse(out.exists())
