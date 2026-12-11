import unittest
from unittest.mock import Mock,patch
from price_library_ui import PriceLibraryPage,changed_defaults,default_price_rows
from tracker import App


class PriceLibraryTests(unittest.TestCase):
    def test_search_sorted_and_word_order_independent(self):
        values={'soulshot: d grade':'16','iron ore':'30','soulshot: no grade':'8'}
        self.assertEqual(default_price_rows(values,'grade d soulshot'),(('soulshot: d grade','16'),('soulshot: no grade','8')))
        self.assertEqual(default_price_rows(values,'ore iron'),(('iron ore','30'),))
        self.assertEqual(default_price_rows(values,'missing'),())

    def test_validation_canonicalization_and_removal(self):
        old={'soulshot: d grade':'8','iron ore':'20'}
        new=changed_defaults(old,'Soulshot: D-Grade','8 x 2',consumable=True)
        self.assertEqual(new['soulshot: d grade'],'16')
        self.assertEqual(old['soulshot: d grade'],'8')
        self.assertEqual(changed_defaults(new,'Iron Ore',''),{'soulshot: d grade':'16'})
        with self.assertRaises(ValueError):changed_defaults(old,'Iron Ore','8 x 2')
        with self.assertRaises(ValueError):changed_defaults(old,'','5')

    def test_double_click_edits_pointer_row_not_old_selection(self):
        page=PriceLibraryPage.__new__(PriceLibraryPage)
        page.tree=Mock();page.row_names={'0':'iron ore','1':'silver ore'};page.edit=Mock()
        page.tree.identify_region.return_value='cell';page.tree.identify_row.return_value='1'
        event=Mock(x=10,y=45)
        self.assertEqual(page.double_click(event),'break')
        page.tree.selection_set.assert_called_once_with('1')
        page.tree.focus.assert_called_once_with('1')
        page.edit.assert_called_once_with()
        page.edit.reset_mock();page.tree.identify_row.return_value=''
        page.double_click(event);page.edit.assert_not_called()

    def test_refresh_leaves_identical_rows_untouched(self):
        page=PriceLibraryPage.__new__(PriceLibraryPage)
        page.tree=Mock();page.tree.selection.return_value=('0',)
        page.kind=Mock();page.kind.get.return_value='Item values'
        page.query=Mock();page.query.get.return_value=''
        page.row_names={'0':'iron ore'};page.rendered_kind='Item values'
        page.projection=(('iron ore','20'),)
        page.read_defaults=Mock(return_value={'iron ore':'20'})
        page.count=Mock();page.help=Mock();page.empty_status=Mock()
        page.selection_changed=Mock()
        page.refresh()
        page.tree.delete.assert_not_called();page.tree.insert.assert_not_called()
        page.tree.selection_set.assert_not_called();page.tree.see.assert_not_called()
        page.empty_status.set.assert_called_once_with('')

    def test_rebuilt_rows_restore_focus_by_name_not_old_index(self):
        page=PriceLibraryPage.__new__(PriceLibraryPage)
        page.tree=Mock();page.tree.selection.return_value=('0',)
        page.tree.get_children.return_value=('0',)
        page.kind=Mock(get=Mock(return_value='Item values'))
        page.query=Mock(get=Mock(return_value=''))
        page.row_names={'0':'iron ore'};page.rendered_kind='Item values'
        page.projection=(('iron ore','20'),)
        page.read_defaults=Mock(return_value={'bone':'5','iron ore':'20'})
        page.count=Mock();page.help=Mock();page.empty_status=Mock()
        page.selection_changed=Mock()
        page.refresh()
        self.assertEqual(page.row_names,{'0':'bone','1':'iron ore'})
        page.tree.selection_set.assert_called_once_with('1')
        page.tree.focus.assert_called_once_with('1')
        page.tree.see.assert_called_once_with('1')

    def test_new_price_outside_filter_is_revealed_after_save(self):
        page=PriceLibraryPage.__new__(PriceLibraryPage)
        page.kind=Mock();page.kind.get.return_value='Item values'
        page.query=Mock();page.query.get.return_value='iron'
        page.read_defaults=Mock(return_value={'iron ore':'20'})
        page.write_defaults=Mock();page.refresh=Mock()
        self.assertTrue(page.save('Silver Ore','30'))
        page.write_defaults.assert_called_once_with(False,{'iron ore':'20','silver ore':'30'})
        page.query.set.assert_called_once_with('')
        page.refresh.assert_called_once_with(select='silver ore')

    def test_default_write_never_reprices_sessions(self):
        app=App.__new__(App);app.update_busy=False;app.status=Mock()
        app.default_prices={'shot':'8'};app.default_loot_prices={'ore':'5'}
        app.session_prices={'shot':'7'};app.session_loot_prices={'ore':'3'}
        with patch('tracker.save_prices') as shots,patch('tracker.save_loot_prices') as loot:
            app.write_price_defaults(True,{'shot':'16'})
            app.write_price_defaults(False,{'ore':'10'})
            shots.assert_called_once_with({'shot':'16'})
            loot.assert_called_once_with({'ore':'10'})
        self.assertEqual(app.session_prices,{'shot':'7'})
        self.assertEqual(app.session_loot_prices,{'ore':'3'})
        self.assertEqual(app.read_price_defaults(True),{'shot':'16'})
        app.read_price_defaults(True)['shot']='99'
        self.assertEqual(app.default_prices,{'shot':'16'})

    def test_failed_save_and_update_guard(self):
        app=App.__new__(App);app.update_busy=False;app.default_prices={'shot':'8'}
        with patch('tracker.save_prices',side_effect=OSError('disk')):
            with self.assertRaises(OSError):app.write_price_defaults(True,{'shot':'16'})
        self.assertEqual(app.default_prices,{'shot':'8'})
        app.update_busy=True
        with self.assertRaises(RuntimeError):app.write_price_defaults(True,{})


if __name__=='__main__':unittest.main()
