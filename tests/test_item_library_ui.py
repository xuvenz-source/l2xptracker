import queue
import unittest
from unittest.mock import Mock,patch
from item_library_ui import ItemLibraryPage


class ItemLibraryLifecycleTests(unittest.TestCase):
    def page(self):
        page=ItemLibraryPage.__new__(ItemLibraryPage)
        page.result=None;page.poll_job=None
        page.icons=Mock();page.icons.root='icons'
        page.install_button=Mock();page.refresh_button=Mock()
        page.status=Mock();page.refresh=Mock();page.on_installed=Mock()
        page.winfo_exists=Mock(return_value=True)
        page.after=Mock(return_value='poll');page.after_cancel=Mock()
        return page

    def test_poll_failure_never_starts_install_worker(self):
        page=self.page();page.after.side_effect=RuntimeError('callback unavailable')
        with patch('item_library_ui.filedialog.askopenfilename',return_value='pack.zip'),patch(
                'item_library_ui.threading.Thread') as thread,patch('item_library_ui.messagebox.showerror'):
            page.install()
        thread.assert_not_called()
        self.assertFalse(page.installing)
        page.install_button.configure.assert_called_with(state='normal')
        page.refresh_button.configure.assert_called_with(state='normal')

    def test_worker_start_failure_cancels_completion_route(self):
        page=self.page()
        with patch('item_library_ui.filedialog.askopenfilename',return_value='pack.zip'),patch(
                'item_library_ui.threading.Thread') as thread,patch('item_library_ui.messagebox.showerror'):
            thread.return_value.start.side_effect=RuntimeError('thread unavailable')
            page.install()
        page.after_cancel.assert_called_once_with('poll')
        self.assertIsNone(page.poll_job)
        self.assertFalse(page.installing)

    def test_worker_success_refreshes_views_and_releases_controls(self):
        page=self.page()
        with patch('item_library_ui.filedialog.askopenfilename',return_value='pack.zip'),patch(
                'item_library_ui.threading.Thread') as thread,patch(
                'icon_pack.install_icon_pack',return_value={'mapped_names':2,'unique_images':1}):
            page.install()
            self.assertTrue(page.installing)
            page.install_button.configure.assert_called_with(state='disabled')
            page.refresh_button.configure.assert_called_with(state='disabled')
            thread.call_args.kwargs['target']()
            page.poll()
        self.assertFalse(page.installing)
        page.refresh.assert_called_once_with()
        page.on_installed.assert_called_once_with()
        page.refresh_button.configure.assert_called_with(state='normal')
        page.status.set.assert_called_with('Installed 2 mappings and 1 unique icons.')

    def test_installation_failure_does_not_refresh_or_replace_catalogue(self):
        page=self.page();page.result=queue.Queue()
        page.result.put((False,'checksum mismatch'))
        with patch('item_library_ui.messagebox.showerror') as error:
            page.poll()
        self.assertFalse(page.installing)
        page.refresh.assert_not_called()
        page.on_installed.assert_not_called()
        error.assert_called_once_with('Item artwork','checksum mismatch',parent=page)

    def test_refresh_failure_after_success_is_not_installation_failure(self):
        page=self.page();page.result=queue.Queue()
        page.result.put((True,{'mapped_names':2,'unique_images':1}))
        page.on_installed.side_effect=RuntimeError('view unavailable')
        with patch('item_library_ui.diagnostic') as log:
            page.poll()
        self.assertFalse(page.installing)
        log.assert_called_once()
        self.assertIn('Artwork installed, but',page.status.set.call_args.args[0])

    def test_lost_completion_schedule_can_be_recovered_without_restarting_worker(self):
        page=self.page();page.result=queue.Queue()
        page.after.side_effect=RuntimeError('callback unavailable')
        with patch('item_library_ui.diagnostic') as log:
            page.poll()
            log.assert_called_once()
        self.assertTrue(page.installing)
        self.assertIsNone(page.poll_job)
        page.result.put((True,{'mapped_names':2,'unique_images':1}))
        page.poll()
        self.assertFalse(page.installing)
        page.on_installed.assert_called_once_with()

    def test_installation_blocks_shutdown_and_update_until_completion(self):
        from tracker import App
        from update_ui import UpdateUI
        app=App.__new__(App);app.root=Mock()
        app.item_library_page=self.page()
        app.item_library_page.result=queue.Queue()
        app.diagnostic_export_busy=False
        update=UpdateUI.__new__(UpdateUI);update.app=app
        with patch('tracker.messagebox.showinfo') as notice:
            self.assertFalse(app.close())
            notice.assert_called_once()
        app.root.destroy.assert_not_called()
        self.assertFalse(update.idle())
        app.item_library_page.result=None
        app.running=app.pending=app.selecting=app.closing=app.update_busy=False
        app.root.grab_current.return_value=None;app.root.winfo_children.return_value=[]
        self.assertTrue(update.idle())


if __name__=='__main__':unittest.main()
