import json,tempfile,unittest
from pathlib import Path
from PIL import Image
from inventory_tiles import ItemIcons,loot_tiles,CACHE_LIMIT

class InventoryTileTests(unittest.TestCase):
    def test_loot_tiles_do_not_merge_distinct_item_names_or_guess_ids(self):
        self.assertEqual(loot_tiles({'Thread':19,'Blue Diamond Necklace Gem':18,'thread':2,'zero':0,'bad':True}),
                         (('Blue Diamond Necklace Gem',18),('Thread',19),('thread',2)))

    def test_local_mapping_fallback_and_detached_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            Image.new('RGBA',(16,16),(255,10,20,255)).save(root/'thread.png')
            Image.new('RGBA',(257,1)).save(root/'big.png')
            (root/'bad.png').write_text('not an image')
            (root/'manifest.json').write_text(json.dumps({'Thread':'thread.png','Missing':'missing.png',
                'Ambiguous':'thread.png',' ambiguous ':'big.png','Escape':'../thread.png',
                'Bad':'bad.png','Big':'big.png','Windows escape':'..\\thread.png'}))
            icons=ItemIcons(root)
            image=icons.image(' thread ')
            self.assertEqual(image.size,(32,32))
            image.putpixel((0,0),(0,0,0,0))
            self.assertEqual(icons.image('Thread').getpixel((0,0)),(255,10,20,255))
            for item in ('Missing','Ambiguous','Escape','Bad','Big','Windows escape','Unknown'):
                self.assertIsNone(icons.image(item),item)
            self.assertEqual(len(icons.cache),1)

    def test_cache_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            mapping={}
            for i in range(CACHE_LIMIT+2):
                file=f'{i}.png'
                Image.new('RGBA',(2,2),(i,0,0,255)).save(root/file)
                mapping[str(i)]=file
            (root/'manifest.json').write_text(json.dumps(mapping))
            icons=ItemIcons(root)
            for item in mapping:self.assertIsNotNone(icons.image(item))
            self.assertEqual(len(icons.cache),CACHE_LIMIT)
            self.assertNotIn(root/'0.png',[key[0] for key in icons.cache])

    def test_invalid_names_are_filtered_before_sorting(self):
        self.assertEqual(loot_tiles({None:1,7:2,'':2,'Thread':4,'Bad':False}),
                         (('Thread',4),))

    def test_duplicate_manifest_keys_and_reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            Image.new('RGBA',(16,8),(255,0,0,255)).save(root/'a.png')
            Image.new('RGBA',(8,16),(0,255,0,255)).save(root/'b.png')
            manifest=root/'manifest.json'
            manifest.write_text('{"Thread":"a.png","Thread":"b.png","Gem":"a.png"," gem ":7,"Bone":"a.png"}')
            icons=ItemIcons(root)
            self.assertIsNone(icons.image('Thread'))
            self.assertIsNone(icons.image('Gem'))
            image=icons.image('Bone')
            self.assertEqual(image.getpixel((0,0)),(0,0,0,0))
            self.assertEqual(image.getpixel((0,8)),(255,0,0,255))
            self.assertEqual(image.getpixel((31,23)),(255,0,0,255))
            self.assertEqual(image.getpixel((31,24)),(0,0,0,0))
            manifest.write_text('{"Thread":"b.png"}')
            icons.reload()
            self.assertFalse(icons.cache)
            self.assertIsNone(icons.image('Bone'))
            image=icons.image('Thread')
            self.assertEqual(image.getpixel((8,0)),(0,255,0,255))
            self.assertEqual(image.getpixel((0,0)),(0,0,0,0))
            manifest.unlink()
            icons.reload()
            self.assertIsNone(icons.image('Thread'))
