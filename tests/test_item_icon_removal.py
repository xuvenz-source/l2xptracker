"""Artwork removal is reversible in presentation, never deletes source assets."""
import tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from PIL import Image
from inventory_tiles import ItemIcons,import_item_icon,remove_item_icon,LootTileGrid
from target_history_ui import TargetHistoryWindow

class ArtworkRemovalTests(unittest.TestCase):
    def test_shared_image_and_other_mappings_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'icons';source=Path(tmp)/'source.png'
            Image.new('RGBA',(8,8),(1,2,3,255)).save(source)
            image=import_item_icon(root,'Thread',source)
            self.assertEqual(import_item_icon(root,'Bone',source),image)
            self.assertTrue(remove_item_icon(root,' thread '))
            self.assertFalse(remove_item_icon(root,'Thread'))
            icons=ItemIcons(root)
            self.assertIsNone(icons.image('Thread'));self.assertIsNotNone(icons.image('Bone'))
            self.assertTrue(image.exists());self.assertTrue(source.exists())

    def test_ambiguous_manifest_and_failed_publication_are_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=root/'manifest.json'
            before=b'{"Thread":"a.png"," thread ":"b.png"}'
            manifest.write_bytes(before)
            with self.assertRaises(ValueError):remove_item_icon(root,'Thread')
            self.assertEqual(manifest.read_bytes(),before)
            before=b'{"Thread":"a.png","Bone":"b.png"}';manifest.write_bytes(before)
            with patch('inventory_tiles.os.replace',side_effect=OSError('disk')):
                with self.assertRaises(OSError):remove_item_icon(root,'Thread')
            self.assertEqual(manifest.read_bytes(),before)
            self.assertFalse(list(root.glob('.item-icon-*.tmp')))

    def test_missing_root_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'missing'
            self.assertFalse(remove_item_icon(root,'Thread'));self.assertFalse(root.exists())
            with self.assertRaises(ValueError):remove_item_icon(root,'')

    def test_confirmation_and_current_selection_guard(self):
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.win=Mock();w.win.winfo_exists.return_value=True
        w.loot_row=dict(loot={'Thread':3});w.grid=Mock();w.grid.icons.root=Path('icons');w.render_loot=Mock()
        with patch('target_history_ui.messagebox.askyesno',side_effect=[False,True]) as ask,patch('target_history_ui.remove_item_icon',return_value=True) as remove:
            w.remove_icon('Bone');ask.assert_not_called()
            w.remove_icon('Thread');remove.assert_not_called()
            w.remove_icon('Thread');remove.assert_called_once_with(Path('icons'),'Thread')
            w.grid.reload_icons.assert_called_once();w.render_loot.assert_called_once()
        self.assertEqual(w.loot_row,dict(loot={'Thread':3}))

    def test_menu_binds_actual_name_and_keyboard_location(self):
        grid=LootTileGrid.__new__(LootTileGrid);grid.icons=Mock(mapping={'thread':'a.png'})
        grid.on_icon_import=Mock();grid.on_icon_remove=Mock()
        event=Mock(keysym='F10');event.widget._loot_artwork_menu=None;event.widget.winfo_rootx.return_value=20;event.widget.winfo_rooty.return_value=30;event.widget.winfo_height.return_value=42
        with patch('inventory_tiles.tk.Menu') as factory:
            menu=factory.return_value
            self.assertEqual(grid.artwork_menu(event,'Thread'),'break')
            menu.tk_popup.assert_called_once_with(20,72)
            assign,remove=menu.add_command.call_args_list
            menu.entryconfigure.assert_called_once_with(1,state='normal')
            assign.kwargs['command']();remove.kwargs['command']()
            grid.on_icon_import.assert_called_once_with('Thread');grid.on_icon_remove.assert_called_once_with('Thread')
            menu.destroy.assert_not_called()
            grid.artwork_menu(event,'Thread');factory.assert_called_once()
            menu.reset_mock();event.widget._loot_artwork_menu=None;grid.artwork_menu(event,'Bone')
            menu.entryconfigure.assert_called_once_with(1,state='disabled')

if __name__=='__main__':unittest.main()
