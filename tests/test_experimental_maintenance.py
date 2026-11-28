import unittest,tempfile,json,hashlib,zipfile,shutil
from pathlib import Path
from unittest.mock import patch
import numpy as np
from ornate_globe import liquid_layer,_render,render_globe
from experimental_tahoma import coverage,safe_candidates
from font_library import string_mask
from test_updater import install
from updater import stage_update,switch_install,install_manifest
from version import APP_NAME,MARKER,zip_name

class ExperimentalMaintenanceTests(unittest.TestCase):
    def test_liquid_cache_reused_without_mutation(self):
        liquid_layer.cache_clear();_render.cache_clear()
        before=np.asarray(liquid_layer('hp',120,89)).copy()
        a=render_globe('hp',120,.89,'449/505 - 89%')
        b=render_globe('hp',120,.89,'450/505 - 89%')
        self.assertEqual(liquid_layer.cache_info().misses,1)
        self.assertGreaterEqual(liquid_layer.cache_info().hits,2)
        self.assertTrue(np.array_equal(before,np.asarray(liquid_layer('hp',120,89))))
        self.assertFalse(np.array_equal(np.asarray(a),np.asarray(b)))
        _render.cache_clear();liquid_layer.cache_clear()
        self.assertEqual(a.tobytes(),render_globe('hp',120,.89,'449/505 - 89%').tobytes())
    def test_liquid_cache_bounded(self):
        liquid_layer.cache_clear()
        for i in range(12):liquid_layer('mp',80,i)
        self.assertLessEqual(liquid_layer.cache_info().currsize,8)
        self.assertNotEqual(liquid_layer('hp',80,50).tobytes(),liquid_layer('mp',80,50).tobytes())
    def test_coverage_and_collision(self):
        ref={'1':(string_mask('1/1'),),'7':(string_mask('11/01'),)}
        generated={'1':'1/1','2':'11/01','3':'10/11','4':'10/11','5':'11/10'}
        r=coverage('Medium',generated,ref)['digits']
        self.assertEqual(r['1']['status'],'exact')
        self.assertEqual(r['2']['conflicts'],['7'])
        self.assertEqual(r['3']['duplicates'],['4'])
        self.assertEqual(r['5']['status'],'unvalidated')
        self.assertEqual(r['6']['status'],'missing_candidate')
        with patch('experimental_tahoma.candidates',return_value=generated),patch('experimental_tahoma.known_shapes',return_value=ref):
            self.assertEqual(safe_candidates('Medium'),{'1':'1/1','5':'11/10'})
    def test_full_channel_switch_and_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve();old=p/'old';new=p/'new';install(old,'0.61.4');install(new,'0.61')
            (new/'Build self-test.json').write_text(json.dumps(dict(ok=True,app_version='0.61',channel='stable')))
            (new/MARKER).write_text(json.dumps(install_manifest(new,'0.61')))
            name=zip_name('0.61');archive=p/name
            with zipfile.ZipFile(archive,'w') as z:
                for f in new.rglob('*'):z.write(f,APP_NAME+'/'+f.relative_to(new).as_posix())
            checksum=(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+name).encode()
            info=dict(version='0.61',channel='stable',switching=True,name=name,url='full',checksum='hash')
            with patch('updater.VERSION','0.61.4'),patch('updater.BUILD_CHANNEL','experimental'),patch('updater.load_update_channel',return_value='stable'),patch('updater.small',return_value=checksum),patch('updater.download',side_effect=lambda url,dest,digest:shutil.copyfile(archive,dest)),patch('updater.smoke_test'):
                stage=stage_update(info,old)
                with self.assertRaisesRegex(RuntimeError,'restored'):
                    switch_install(old,stage,'0.61',launch=lambda _:(_ for _ in ()).throw(RuntimeError('startup failure')),channel='stable')
                self.assertEqual(json.loads((old/MARKER).read_text())['version'],'0.61.4')
                stage=stage_update(info,old)
                backup=switch_install(old,stage,'0.61',launch=lambda _:None,channel='stable')
                self.assertEqual(json.loads((old/MARKER).read_text())['version'],'0.61')
                self.assertEqual(json.loads((backup/MARKER).read_text())['version'],'0.61.4')
