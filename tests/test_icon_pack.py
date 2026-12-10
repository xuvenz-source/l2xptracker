import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from PIL import Image
from icon_pack import install_icon_pack
from inventory_tiles import ItemIcons


def fixture(path, mutate=None):
    data=io.BytesIO()
    Image.new('RGBA',(32,32),(180,70,20,255)).save(data,format='PNG')
    png=data.getvalue()
    filename='icon-'+hashlib.sha256(png).hexdigest()+'.png'
    prefix='catalogue/c1/'
    members={
        'active-catalogue.json':json.dumps({'chronicle':'c1'}),
        prefix+'manifest.json':json.dumps({'Iron Ore':filename}),
        prefix+'provenance.json':json.dumps({'source':'https://l2hub.info','chronicle':'c1',
            'mapped_names':1,'item_records':1,'unique_images':1,
            'records':[{'name':'Iron Ore','file':filename}]}),
        prefix+filename:png,
    }
    if mutate:mutate(members,prefix,filename)
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,raw in members.items():z.writestr(name,raw)
    path.with_name(path.name+'.sha256').write_text(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.name+'\n')


class IconPackTests(unittest.TestCase):
    def test_install_and_loader(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'icons.zip';root=base/'local'
            fixture(source)
            result=install_icon_pack(source,root)
            self.assertEqual(result,dict(chronicle='c1',mapped_names=1,unique_images=1))
            icons=ItemIcons(root)
            self.assertEqual(icons.image('Iron Ore').getpixel((0,0)),(180,70,20,255))
            self.assertIsNone(icons.image('Unknown'))

    def test_manual_mapping_preserved_and_previous_generation_retained(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'icons.zip';root=base/'local'
            fixture(source);install_icon_pack(source,root)
            old=(root/'active-catalogue.json').read_bytes()
            old_dir=root/'catalogue'/json.loads(old)['pack']
            manual=root/'manual.png'
            Image.new('RGBA',(32,32),(0,0,255,255)).save(manual)
            manifest=root/'manifest.json';manifest.write_text('{"Iron Ore":"manual.png"}')
            install_icon_pack(source,root)
            self.assertTrue(old_dir.exists())
            self.assertEqual(manifest.read_text(),'{"Iron Ore":"manual.png"}')
            self.assertEqual(ItemIcons(root).image('Iron Ore').getpixel((0,0)),(0,0,255,255))

    def test_missing_source_record_is_explicit_and_cannot_supply_mapping(self):
        def missing(m,p,n):
            provenance=json.loads(m[p+'provenance.json'])
            provenance['records'].append({'name':'Absent','file':None,
                'icon_url':'https://l2hub.info/s/icons/absent.png','missing_http_status':404})
            provenance.update(item_records=2,unavailable_item_records=1,
                unavailable_names=1,unavailable_icon_urls=1)
            m[p+'provenance.json']=json.dumps(provenance)
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'icons.zip';root=base/'local'
            fixture(source,missing);install_icon_pack(source,root)
            self.assertIsNone(ItemIcons(root).image('Absent'))
            old=(root/'active-catalogue.json').read_bytes()
            def wrong_mapping(m,p,n):
                missing(m,p,n)
                manifest=json.loads(m[p+'manifest.json']);manifest['Absent']=n
                m[p+'manifest.json']=json.dumps(manifest)
                provenance=json.loads(m[p+'provenance.json']);provenance['mapped_names']=2
                m[p+'provenance.json']=json.dumps(provenance)
            fixture(source,wrong_mapping)
            with self.assertRaises(ValueError):install_icon_pack(source,root)
            self.assertEqual((root/'active-catalogue.json').read_bytes(),old)

    def test_bad_checksum_never_activates(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'icons.zip';root=base/'local'
            fixture(source);source.with_name(source.name+'.sha256').write_text('0'*64+'  '+source.name)
            with self.assertRaises(ValueError):install_icon_pack(source,root)
            self.assertFalse((root/'active-catalogue.json').exists())

    def test_unexpected_archive_member_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'icons.zip';root=base/'local'
            fixture(source,lambda m,p,n:m.update({'../escape.png':b'bad'}))
            with self.assertRaises(ValueError):install_icon_pack(source,root)
            self.assertFalse((base/'escape.png').exists())

    def test_invalid_artwork_preserves_previous_pointer(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'icons.zip';root=base/'local'
            fixture(source);install_icon_pack(source,root)
            old=(root/'active-catalogue.json').read_bytes()
            dirs=set((root/'catalogue').iterdir())
            def corrupt(m,p,n):
                data=io.BytesIO();Image.new('RGBA',(32,32),(1,2,3,255)).save(data,format='PNG')
                m[p+n]=data.getvalue()
            fixture(source,corrupt)
            with self.assertRaises(ValueError):install_icon_pack(source,root)
            self.assertEqual((root/'active-catalogue.json').read_bytes(),old)
            self.assertEqual(set((root/'catalogue').iterdir()),dirs)

    def test_failed_activation_cleans_staged_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);source=base/'icons.zip';root=base/'local'
            fixture(source)
            with patch('icon_pack._atomic_bytes',side_effect=OSError('disk full')):
                with self.assertRaises(OSError):install_icon_pack(source,root)
            self.assertFalse((root/'active-catalogue.json').exists())
            self.assertEqual(list((root/'catalogue').iterdir()),[])


if __name__=='__main__':unittest.main()
