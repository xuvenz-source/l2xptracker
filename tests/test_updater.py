import hashlib,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from updater import release_info,expected_hash,extract_portable,install_manifest,validate_install,switch_install,safe_url,version_key,REPO
from version import VERSION,APP_NAME,EXE_NAME,HELPER_NAME,MARKER,zip_name

NEXT_VERSION='.'.join([*VERSION.split('.')[:-1],str(int(VERSION.split('.')[-1])+1)])

def release(version=NEXT_VERSION):
    name=zip_name(version);tag='v'+version
    return dict(tag_name=tag,assets=[dict(name=x,browser_download_url=f'https://github.com/{REPO}/releases/download/{tag}/{x}') for x in (name,name+'.sha256')])

def install(root,version):
    root.mkdir(parents=True)
    for name in (EXE_NAME,HELPER_NAME):(root/name).write_text(version)
    for name in ('_internal','ocr'):(root/name).mkdir()
    (root/MARKER).write_text(json.dumps(install_manifest(root,version)))

class UpdateTests(unittest.TestCase):
    def test_release(self):
        self.assertEqual(release_info(release())['version'],NEXT_VERSION)
        self.assertIsNone(release_info(release(VERSION)))
        self.assertIsNone(release_info(dict(release(),draft=True)))
        self.assertIsNone(release_info(dict(release(),prerelease=True)))
        self.assertGreater(version_key('0.100'),version_key('0.21'))
        with self.assertRaises(ValueError):release_info(dict(release(),assets=[]))
        with self.assertRaises(ValueError):safe_url('https://github.com.evil.example/file')
    def test_hash(self):
        name=zip_name(NEXT_VERSION);digest=hashlib.sha256(b'x').hexdigest()
        self.assertEqual(expected_hash((digest+'  '+name+'\n').encode(),name),digest)
        with self.assertRaises(ValueError):expected_hash((digest+'  wrong.zip').encode(),name)
    def test_zip_paths(self):
        for name in ('../evil',APP_NAME+'/../evil',APP_NAME+'/file:stream',APP_NAME+'/CON',APP_NAME+'/bad\\path'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                p=Path(d);z=p/'x.zip'
                # Preserve the raw name even when ZipInfo normalizes Windows
                # separators during construction. This is an adversarial ZIP.
                entry=zipfile.ZipInfo(name)
                entry.filename=name
                with zipfile.ZipFile(z,'w') as out:out.writestr(entry,'bad')
                with self.assertRaises(ValueError):extract_portable(z,p/'stage')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);z=p/'x.zip'
            with zipfile.ZipFile(z,'w') as out:out.writestr(APP_NAME+'/file.txt','ok')
            self.assertEqual((extract_portable(z,p/'stage')/'file.txt').read_text(),'ok')
    def test_nul_and_case_collision(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);z=p/'x.zip'
            with zipfile.ZipFile(z,'w') as out:out.writestr(APP_NAME+'/fileXhidden','bad')
            z.write_bytes(z.read_bytes().replace(b'fileXhidden',b'file\x00hidden'))
            with self.assertRaises(ValueError):extract_portable(z,p/'stage')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);z=p/'x.zip'
            with zipfile.ZipFile(z,'w') as out:
                out.writestr(APP_NAME+'/File.txt','one')
                out.writestr(APP_NAME+'/file.txt','two')
            with self.assertRaises(ValueError):extract_portable(z,p/'stage')
    @patch('updater.BUILD_CHANNEL','stable')
    def test_switch_and_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve();root=p/'current';stage=p/'.l2tracker-update-test'
            install(root,VERSION);install(stage/APP_NAME,NEXT_VERSION)
            backup=switch_install(root,stage,NEXT_VERSION,launch=lambda r:None,channel='stable')
            validate_install(root,NEXT_VERSION);validate_install(backup,VERSION)
    @patch('updater.BUILD_CHANNEL','stable')
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve();root=p/'current';stage=p/'.l2tracker-update-test'
            install(root,VERSION);install(stage/APP_NAME,NEXT_VERSION)
            def fail(r):raise RuntimeError('startup failure')
            with self.assertRaisesRegex(RuntimeError,'restored'):switch_install(root,stage,NEXT_VERSION,launch=fail,channel='stable')
            validate_install(root,VERSION)
    def test_unrelated_files_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()/'current';install(p,VERSION)
            (p/'personal.txt').write_text('preserve me')
            with self.assertRaises(ValueError):validate_install(p,VERSION)

    def test_invalid_hierarchy_is_rejected_before_any_payload_write(self):
        for names in (
            ('valid.txt','Folder/one.txt','folder/two.txt'),
            ('valid.txt','Folder','Folder/child.txt'),
            ('valid.txt','Folder/child.txt','Folder'),
            ('valid.txt','Folder/child.txt','folder/'),
            ('valid.txt','../invalid'),
        ):
            with self.subTest(names=names),tempfile.TemporaryDirectory() as d:
                p=Path(d);archive=p/'update.zip';stage=p/'stage'
                with zipfile.ZipFile(archive,'w') as z:
                    for name in names:z.writestr(APP_NAME+'/'+name,b'' if name.endswith('/') else b'file')
                with self.assertRaises(ValueError):extract_portable(archive,stage)
                self.assertFalse((stage/APP_NAME).exists())

    def test_explicit_directory_after_implicit_parent_is_supported(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);archive=p/'update.zip'
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr(APP_NAME+'/folder/child.txt','ok')
                z.writestr(APP_NAME+'/folder/',b'')
                z.writestr(APP_NAME+'/',b'')
            root=extract_portable(archive,p/'stage')
            self.assertEqual((root/'folder'/'child.txt').read_text(),'ok')

    def test_portable_extraction_never_writes_into_existing_payload(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);archive=p/'update.zip';stage=p/'stage'
            root=stage/APP_NAME;root.mkdir(parents=True)
            (root/'personal.txt').write_text('keep')
            with zipfile.ZipFile(archive,'w') as z:z.writestr(APP_NAME+'/new.txt','update')
            with self.assertRaisesRegex(ValueError,'already exists'):extract_portable(archive,stage)
            self.assertEqual(list(root.iterdir()),[root/'personal.txt'])
            self.assertEqual((root/'personal.txt').read_text(),'keep')

    def test_mismatched_zip_entry_types_rejected(self):
        import stat
        for name,mode,data in (('directory/',stat.S_IFREG,b''),('file',stat.S_IFDIR,b''),('directory/',stat.S_IFDIR,b'payload')):
            with self.subTest(name=name,mode=mode),tempfile.TemporaryDirectory() as d:
                p=Path(d);archive=p/'update.zip'
                entry=zipfile.ZipInfo(APP_NAME+'/'+name)
                entry.create_system=3;entry.external_attr=(mode|0o755)<<16
                with zipfile.ZipFile(archive,'w') as z:z.writestr(entry,data)
                with self.assertRaisesRegex(ValueError,'type mismatch'):extract_portable(archive,p/'stage')
                self.assertFalse((p/'stage').exists())

    def test_download_rejects_excess_before_writing_extra_chunk(self):
        from updater import download
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'download.zip'
            response=MagicMock();response.__enter__.return_value=response
            response.headers={'Content-Length':'4'}
            response.read.side_effect=[b'ab',b'cde',AssertionError('must not read further')]
            progress=MagicMock()
            with patch('updater.open_url',return_value=response):
                with self.assertRaisesRegex(ValueError,'exceeds expected size'):
                    download('test',target,'unused',progress=progress,expected_size=4)
            self.assertEqual(target.read_bytes(),b'ab')
            self.assertEqual(response.read.call_count,2)

    def test_known_and_unknown_download_lengths_preserve_checksum_verification(self):
        from updater import download
        from unittest.mock import MagicMock
        payload=b'correct payload'
        digest=hashlib.sha256(payload).hexdigest()
        for length in (str(len(payload)),None):
            with self.subTest(length=length),tempfile.TemporaryDirectory() as d:
                response=MagicMock();response.__enter__.return_value=response
                response.headers={} if length is None else {'Content-Length':length}
                response.read.side_effect=[payload,b'']
                target=Path(d)/'update.zip'
                with patch('updater.open_url',return_value=response):
                    download('test',target,digest)
                self.assertEqual(target.read_bytes(),payload)

    def test_oversized_installation_marker_rejected_before_json_decode(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()/'install';install(root,VERSION)
            (root/MARKER).write_bytes(b' '*65537)
            with patch('updater.json.loads') as decode:
                with self.assertRaisesRegex(ValueError,'Invalid installation marker'):validate_install(root,VERSION)
            decode.assert_not_called()

    def test_fresh_self_test_identity_enforced_for_channel_aware_builds(self):
        from updater import smoke_test
        from unittest.mock import Mock
        cases=[
            (dict(ok=True,app_version=NEXT_VERSION,channel='experimental'),0,True),
            (dict(ok=True,app_version=VERSION,channel='experimental'),0,False),
            (dict(ok=True,app_version=NEXT_VERSION,channel='stable'),0,False),
            (dict(ok=True),0,False),
            (dict(ok=1,app_version=NEXT_VERSION,channel='experimental'),0,False),
            (dict(ok=True,app_version=NEXT_VERSION,channel='experimental'),1,False),
        ]
        for data,code,accepted in cases:
            with self.subTest(data=data,code=code),tempfile.TemporaryDirectory() as d:
                root=Path(d);report=root/'fresh.json'
                def run(*args,**kwargs):
                    report.write_text(json.dumps(data),encoding='utf-8')
                    return Mock(returncode=code)
                with patch('updater.subprocess.run',side_effect=run):
                    if accepted:
                        smoke_test(root,report,version=NEXT_VERSION,channel='experimental',require_identity=True)
                    else:
                        with self.assertRaisesRegex(RuntimeError,'current version unchanged'):
                            smoke_test(root,report,version=NEXT_VERSION,channel='experimental',require_identity=True)

    def test_legacy_stable_self_test_without_identity_remains_compatible(self):
        from updater import smoke_test
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);report=root/'fresh.json'
            def run(*args,**kwargs):
                report.write_text(json.dumps({'ok':True}),encoding='utf-8')
                return Mock(returncode=0)
            with patch('updater.subprocess.run',side_effect=run):
                smoke_test(root,report,version=NEXT_VERSION,channel='stable')

    def test_stale_self_test_report_cannot_satisfy_new_invocation(self):
        from updater import smoke_test
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);report=root/'fresh.json'
            report.write_text(json.dumps({'ok':True}),encoding='utf-8')
            with patch('updater.subprocess.run') as run:
                with self.assertRaisesRegex(ValueError,'already exists'):smoke_test(root,report)
            run.assert_not_called()

    def test_linked_extraction_ancestor_is_rejected(self):
        import stat
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);archive=p/'update.zip';stage=p/'stage'
            stage.mkdir()
            with zipfile.ZipFile(archive,'w') as z:z.writestr(APP_NAME+'/file.txt','ok')
            original=Path.lstat
            def lstat(path,*args,**kwargs):
                if path==stage:return Mock(st_mode=stat.S_IFDIR,st_file_attributes=0x400)
                return original(path,*args,**kwargs)
            with patch.object(Path,'lstat',lstat):
                with self.assertRaisesRegex(ValueError,'Unsafe extraction destination'):
                    extract_portable(archive,stage/'child')
            self.assertFalse((stage/'child').exists())

    def test_experimental_full_staging_requires_runtime_identity_and_preserves_old_install(self):
        from updater import stage_update,validate_channel_target
        from unittest.mock import Mock
        import shutil
        for matching in (True,False):
            with self.subTest(matching=matching),tempfile.TemporaryDirectory() as d:
                p=Path(d).resolve();old=p/'old';new=p/'new';archive=p/'full.zip'
                install(old,VERSION);install(new,NEXT_VERSION)
                (new/'Build self-test.json').write_text(json.dumps(dict(ok=True,app_version=NEXT_VERSION,channel='experimental')),encoding='utf-8')
                (new/'diagnostics').mkdir()
                (new/MARKER).write_text(json.dumps(install_manifest(new,NEXT_VERSION)),encoding='utf-8')
                with zipfile.ZipFile(archive,'w') as z:
                    for path in new.rglob('*'):
                        z.write(path,APP_NAME+'/'+path.relative_to(new).as_posix())
                name=zip_name(NEXT_VERSION)
                info=dict(version=NEXT_VERSION,channel='experimental',name=name,url='full',checksum='hash')
                checksum=(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+name).encode()
                def download(url,dest,digest):
                    self.assertEqual(digest,hashlib.sha256(archive.read_bytes()).hexdigest())
                    shutil.copyfile(archive,dest)
                def run(args,**kwargs):
                    Path(args[-1]).write_text(json.dumps(dict(ok=True,app_version=NEXT_VERSION if matching else VERSION,channel='experimental')),encoding='utf-8')
                    return Mock(returncode=0)
                with patch('updater.BUILD_CHANNEL','experimental'),patch('updater.load_update_channel',return_value='experimental'),patch('updater.small',return_value=checksum),patch('updater.download',side_effect=download),patch('updater.subprocess.run',side_effect=run):
                    if matching:
                        stage=stage_update(info,old)
                        validate_install(stage/APP_NAME,NEXT_VERSION)
                        validate_channel_target(stage/APP_NAME,NEXT_VERSION,'experimental')
                        self.assertTrue((stage/'smoke.json').exists())
                        self.assertFalse((stage/name).exists())
                    else:
                        with self.assertRaisesRegex(RuntimeError,'current version unchanged'):
                            stage_update(info,old)
                        self.assertEqual(list(p.glob('.l2tracker-update-*')),[])
                validate_install(old,VERSION)
                self.assertEqual((old/EXE_NAME).read_text(),VERSION)
