import json,tempfile,unittest
from pathlib import Path
from PIL import Image
from inventory_tiles import ItemIcons,loot_tiles,CACHE_LIMIT,tile_page,item_yield_text,PAGE_SIZE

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

    def test_page_budget_search_quantity_order_and_clamping(self):
        loot={f'Item {i:03}':i+1 for i in range(125)}
        loot.update({'Thread':200,'thread':199,'Invalid':False})
        page=tile_page(loot,order='quantity')
        self.assertEqual(len(page['tiles']),PAGE_SIZE)
        self.assertEqual(page['tiles'][:2],(('Thread',200),('thread',199)))
        self.assertEqual(page['matching'],127)
        self.assertEqual(page['pages'],3)
        last=tile_page(loot,order='quantity',page=99)
        self.assertEqual(last['page'],2)
        self.assertEqual(len(last['tiles']),31)
        self.assertEqual(tile_page(loot,'THREAD',page=2)['tiles'],(('Thread',200),('thread',199)))
        self.assertEqual(tile_page(loot,'missing')['pages'],1)
        self.assertEqual(tile_page(loot,'missing')['tiles'],())
        self.assertEqual(len(loot),128)

    def test_item_yield_is_exact_units_not_drop_probability(self):
        self.assertEqual(item_yield_text(7,3),'2.33 / est. kill')
        self.assertEqual(item_yield_text(0,3),'0.00 / est. kill')
        self.assertIsNone(item_yield_text(7,0))
        self.assertIsNone(item_yield_text(7,None))
        self.assertEqual(item_yield_text(10**30,1),f'{10**30:,}.00 / est. kill')

    def test_import_normalizes_png_and_replaces_only_selected_mapping(self):
        from inventory_tiles import import_item_icon
        from PIL.PngImagePlugin import PngInfo
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'icons';source=Path(tmp)/'source.png'
            info=PngInfo();info.add_text('private','not retained')
            Image.new('RGBA',(16,8),(255,0,0,128)).save(source,pnginfo=info)
            first=import_item_icon(root,'Thread',source)
            second=import_item_icon(root,'Bone',source)
            self.assertEqual(first,second)
            with Image.open(first) as image:
                self.assertNotIn('private',image.info)
                self.assertEqual(image.getpixel((0,0)),(255,0,0,128))
            Image.new('RGBA',(8,8),(0,255,0,255)).save(source)
            third=import_item_icon(root,' thread ',source)
            self.assertNotEqual(first,third)
            icons=ItemIcons(root)
            self.assertEqual(icons.image('Thread').getpixel((0,0)),(0,255,0,255))
            self.assertEqual(icons.image('Bone').getpixel((0,8)),(255,0,0,128))

    def test_import_refuses_ambiguous_manifest_without_overwrite(self):
        from inventory_tiles import import_item_icon
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source.png'
            Image.new('RGBA',(8,8)).save(source)
            manifest=root/'manifest.json'
            old=b'{"Thread":"a.png"," thread ":"b.png"}'
            manifest.write_bytes(old)
            with self.assertRaises(ValueError):import_item_icon(root,'Gem',source)
            self.assertEqual(manifest.read_bytes(),old)
            self.assertEqual(sorted(x.name for x in root.iterdir()),['manifest.json','source.png'])

    def test_failed_manifest_publication_preserves_previous_mapping(self):
        from inventory_tiles import import_item_icon
        from unittest.mock import patch
        import inventory_tiles
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source.png'
            Image.new('RGBA',(8,8),(1,2,3,255)).save(source)
            import_item_icon(root,'Thread',source)
            manifest=root/'manifest.json';before=manifest.read_bytes()
            Image.new('RGBA',(8,8),(3,2,1,255)).save(source)
            original=inventory_tiles.os.replace
            def fail(source,destination):
                # The importer resolves the root; Windows temporary paths
                # may differ from their canonical spelling. Match the actual
                # publication target, not an unresolved path alias.
                if Path(destination).name=='manifest.json':raise OSError('disk')
                original(source,destination)
            with patch('inventory_tiles.os.replace',side_effect=fail):
                with self.assertRaises(OSError):import_item_icon(root,'Thread',source)
            self.assertEqual(manifest.read_bytes(),before)
            self.assertFalse(list(root.glob('.item-icon-*.tmp')))
            self.assertEqual(ItemIcons(root).image('Thread').getpixel((0,0)),(1,2,3,255))

    def test_import_callback_cancels_or_updates_only_current_item(self):
        from unittest.mock import Mock,patch
        from target_history_ui import TargetHistoryWindow
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.win=Mock();w.win.winfo_exists.return_value=True
        w.loot_row=dict(loot={'Thread':3});w.grid=Mock();w.grid.icons.root=Path('local-icons')
        w.render_loot=Mock()
        with patch('target_history_ui.filedialog.askopenfilename',side_effect=['','source.png']) as picker,patch(
                'target_history_ui.import_item_icon') as importer:
            w.assign_icon('Unknown')
            picker.assert_not_called()
            w.assign_icon('Thread')
            importer.assert_not_called()
            w.assign_icon('Thread')
            importer.assert_called_once_with(Path('local-icons'),'Thread','source.png')
            w.grid.reload_icons.assert_called_once_with()
            w.render_loot.assert_called_once_with()

    def test_bounded_reader_rejects_disguised_and_animated_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            first=Image.new('RGBA',(8,8),(1,2,3,255))
            second=Image.new('RGBA',(8,8),(3,2,1,255))
            first.convert('RGB').save(root/'fake.png',format='JPEG')
            first.save(root/'animation.png',save_all=True,append_images=[second],duration=100,loop=0)
            (root/'manifest.json').write_text(json.dumps({'Fake':'fake.png','Animated':'animation.png'}))
            icons=ItemIcons(root)
            self.assertIsNone(icons.image('Fake'))
            self.assertIsNone(icons.image('Animated'))
            self.assertFalse(icons.cache)

    def test_filtered_page_matches_original_sorting_for_all_orders_and_pages(self):
        import random
        rng=random.Random(917)
        loot={f'{prefix}{i:03}':rng.randrange(1,30) for prefix in ('Item ','item ','Gem ') for i in range(100)}
        loot.update({'':1,None:2,'invalid':True,'zero':0})
        for query in ('','iTeM','gem 0','missing'):
            for order in ('name','quantity'):
                expected=[r for r in loot_tiles(loot) if query.casefold() in r[0].casefold()]
                if order=='quantity':expected.sort(key=lambda r:(-r[1],r[0].casefold(),r[0]))
                for requested in (-1,0,1,3,999):
                    page=tile_page(loot,query,order,requested,page_size=13)
                    index=max(0,min(max(1,(len(expected)+12)//13)-1,requested))
                    self.assertEqual(page['tiles'],tuple(expected[index*13:(index+1)*13]))
                    self.assertEqual(page['matching'],len(expected))

    def test_preordered_page_does_not_sort_again_and_skips_unchanged_widgets(self):
        from unittest.mock import Mock,patch
        from inventory_tiles import LootTileGrid
        grid=LootTileGrid.__new__(LootTileGrid)
        grid.drawn=True;grid.tiles=(('Thread',5),('Bone',2));grid.kills=4
        grid.winfo_children=Mock(side_effect=AssertionError('unchanged page rebuilt'))
        with patch('inventory_tiles.tile_page',side_effect=AssertionError('page sorted again')):
            grid.update_page(grid.tiles,kills=4)
        grid.winfo_children.assert_not_called()
        with self.assertRaises(ValueError):grid.update_page(tuple(('Item',1) for _ in range(PAGE_SIZE+1)))


    def test_page_cache_reuses_order_and_detects_exact_value_changes(self):
        from inventory_tiles import LootPageCache,_ordered_tiles
        from unittest.mock import patch
        loot={f'Item {i:03}':i+1 for i in range(125)}
        cache=LootPageCache()
        expected=[tile_page(loot,order='quantity',page=i) for i in range(3)]
        with patch('inventory_tiles._ordered_tiles',wraps=_ordered_tiles) as sort:
            for i in range(3):
                self.assertEqual(cache.get(loot,order='quantity',page=i),expected[i])
            sort.assert_called_once()
            self.assertEqual(cache.get(dict(loot),order='quantity',page=0),expected[0])
            sort.assert_called_once()
            loot['Item 000']=200
            self.assertEqual(cache.get(loot,order='quantity')['tiles'][0],('Item 000',200))
            self.assertEqual(sort.call_count,2)
            cache.get(loot,'ITEM 0',order='quantity')
            self.assertEqual(sort.call_count,3)
            cache.get(loot,' item 0 ',order='quantity',page=1)
            self.assertEqual(sort.call_count,3)
            cache.get(loot,'item 0',order='name')
            self.assertEqual(sort.call_count,4)
            cache.invalidate()
            self.assertEqual(cache.rows,())
            cache.get(loot,'item 0',order='name')
            self.assertEqual(sort.call_count,5)

    def test_page_cache_bounds_and_noncanonical_input_match_standalone(self):
        from inventory_tiles import LootPageCache
        cache=LootPageCache()
        large={str(i):i+1 for i in range(cache.LIMIT+1)}
        for loot in (large,{'Thread':True,'Ore':2,None:1}):
            self.assertEqual(cache.get(loot,order='quantity',page=999),
                             tile_page(loot,order='quantity',page=999))
            self.assertIsNone(cache.key)
            self.assertEqual(cache.rows,())
        small={'Thread':1}
        cache.get(small)
        with self.assertRaises(ValueError):cache.get(small,order='invalid')
        self.assertEqual(cache.get(small),tile_page(small))
        with self.assertRaises(ValueError):cache.get(small,page_size=49)

    def test_loot_page_scroll_resets_only_when_logical_page_changes(self):
        from unittest.mock import Mock
        from target_history_ui import TargetHistoryWindow
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.loot_job=None;w.loot_page=0;w.loot_key=('hero','bee')
        w.loot_row=dict(loot={f'Item {i:03}':i+1 for i in range(100)},kills=3,target='Bee')
        w.loot_query=Mock(get=Mock(return_value=''));w.loot_order=Mock(get=Mock(return_value='quantity'))
        w.loot_page_label=Mock();w.loot_previous=Mock();w.loot_next=Mock()
        w.grid=Mock();w.loot_canvas=Mock()
        w.render_loot()
        w.loot_canvas.yview_moveto.assert_called_once_with(0)
        w.render_loot()
        w.loot_row['loot']['Item 099']=150
        w.render_loot()
        w.loot_canvas.yview_moveto.assert_called_once()
        w.move_loot_page(1)
        self.assertEqual(w.loot_canvas.yview_moveto.call_count,2)
        self.assertEqual(w.loot_page,1)
        w.loot_query.get.return_value='Item 09'
        w.reset_loot_page()
        self.assertEqual(w.loot_canvas.yview_moveto.call_count,3)
        self.assertEqual(w.loot_page,0)
        w.loot_key=('hero','ant')
        w.render_loot()
        self.assertEqual(w.loot_canvas.yview_moveto.call_count,4)
