"""Qt interaction checks in an isolated profile; no network required."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QListWidget, QPushButton
from xsave.core import Store
from xsave.ui import MainWindow,STYLE

app=QApplication.instance() or QApplication([]);app.setStyle('Fusion');app.setStyleSheet(STYLE)


class UiTests(unittest.TestCase):
    def test_missing_update_plan_keeps_window_and_download_worker_usable(self):
        self.window.apply_plan={'plan':str(self.root/'updates/missing.json')}
        with patch('xsave.ui.QMessageBox.warning') as warning:
            self.assertFalse(self.window.close());warning.assert_called_once()
        self.assertIsNone(self.window.apply_plan)
        self.assertFalse(self.window.worker.downloader.closing.is_set())
        self.assertTrue(self.window.worker.isRunning())

    def test_update_preference_persists_and_active_download_blocks_install(self):
        self.window.auto_updates.setChecked(False)
        self.assertFalse(self.store.settings()['auto_updates'])
        with patch.object(self.window,'check_update') as check:
            self.window.auto_check_update();check.assert_not_called()
            self.window.auto_updates.setChecked(True);self.window.auto_check_update();check.assert_called_once_with(False)
            self.window.auto_check_update();check.assert_called_once()
        job,_=self.store.add('https://x.com/i/status/123456780',self.root/'videos')
        self.window.pending_update={'version':'99.0.0'}
        with patch('xsave.ui.QMessageBox.information') as info,patch('xsave.ui.QMessageBox.question') as confirm:
            self.window.install_update();info.assert_called_once();confirm.assert_not_called()
        self.assertIsNone(self.window.apply_plan)

    def test_history_platform_and_type_combine_with_search_state_and_paging(self):
        for i in range(36):
            job,_=self.store.add('https://xhslink.com/o/photo'+str(i),self.root/'photos')
            self.store.update(job,state='done',media_type='images',title='Gallery '+str(i))
        video,_=self.store.add('https://www.xiaohongshu.com/explore/0123456789abcdef01234567',self.root/'videos')
        self.store.update(video,state='failed',title='Gallery video')
        youtube,_=self.store.add('https://www.youtube.com/watch?v=AbCd_12-xyz',self.root/'videos')
        self.store.update(youtube,state='done',title='YouTube fixture')
        self.window.show_page(1)
        self.window.platform_filter.setCurrentIndex(self.window.platform_filter.findData('xiaohongshu'))
        self.window.type_filter.setCurrentIndex(self.window.type_filter.findData('images'))
        self.assertEqual(len(self.window.history.cards),30);self.assertIn('36',self.window.history_count.text())
        self.window.load_more();self.assertEqual(len(self.window.history.cards),36)
        self.window.type_filter.setCurrentIndex(self.window.type_filter.findData('video'))
        self.assertEqual(self.window.history_limit,30);self.assertEqual(list(self.window.history.cards),[video])
        self.window.filter.setCurrentIndex(self.window.filter.findData('done'));self.assertEqual(len(self.window.history.cards),0)
        self.window.platform_filter.setCurrentIndex(self.window.platform_filter.findData('youtube'))
        self.assertEqual(list(self.window.history.cards),[youtube])
        self.window.search.setText('absent');self.assertEqual(len(self.window.history.cards),0)
        self.window.search.clear();self.assertEqual(list(self.window.history.cards),[youtube])
        self.window.show_page(0);self.window.show_page(1);self.assertEqual(list(self.window.history.cards),[youtube])
        self.window.platform_filter.setCurrentIndex(0);self.window.type_filter.setCurrentIndex(0);self.window.filter.setCurrentIndex(0)
        self.assertIn('38',self.window.history_count.text())

    def test_image_history_uses_image_action_and_post_folder(self):
        from unittest.mock import patch
        folder=self.root/'photos'/'XiaoHongShu_0123456789abcdef01234567';folder.mkdir(parents=True)
        file=folder/'001.jpg';file.write_bytes(b'fixture')
        job,_=self.store.add('https://www.xiaohongshu.com/explore/0123456789abcdef01234567',self.root/'photos')
        self.store.update(job,state='done',media_type='images',count=9,files=json.dumps([{'path':str(file),'source_name':'image-1'}]))
        self.window.refresh();card=self.window.recent.cards[job]
        self.assertEqual(card.buttons['play'].text(),'查看图片');self.assertIn('9 张图片',card.stamp.text())
        with patch('xsave.ui.QDesktopServices.openUrl') as opened:
            self.window.open_folder(job);self.assertEqual(Path(opened.call_args.args[0].toLocalFile()),folder)
            self.window.open_video(job);self.assertEqual(Path(opened.call_args.args[0].toLocalFile()),file)
    def test_paste_xiaohongshu_share_text(self):
        url='https://www.xiaohongshu.com/discovery/item/0123456789abcdef01234567?source=webshare&xsec_token=fixture%2B=&xsec_source=pc_share'
        app.clipboard().setText('62 【视频标题 | 小红书】 😆 fixture 😆 '+url)
        self.window.paste();QTest.mouseClick(self.window.download_button,Qt.MouseButton.LeftButton)
        rows,total=self.store.list();self.assertEqual(total,1)
        self.assertEqual(rows[0]['url'],url.replace('/discovery/item/','/explore/').replace('source=webshare&',''))
        self.assertEqual(rows[0]['state'],'queued')

    def test_pause_continue_and_delete_task_buttons(self):
        job,_=self.store.add('https://x.com/i/status/123456789',self.root/'videos');self.window.refresh()
        self.window.recent.cards[job].buttons['pause'].click()
        self.assertEqual(self.store.get(job)['state'],'paused')
        self.window.recent.cards[job].buttons['resume'].click()
        self.assertEqual(self.store.get(job)['state'],'queued')
        from unittest.mock import patch
        from PySide6.QtWidgets import QMessageBox
        with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
            self.window.recent.cards[job].buttons['delete'].click()
        self.assertIsNone(self.store.get(job))

    def test_quality_dialog_waits_and_confirms_chosen_row(self):
        job,_=self.store.add('https://x.com/i/status/123456789',self.root/'videos')
        groups=[{'id':'v','title':'Fixture','formats':[{'id':'high','label':'1920 × 1080'},{'id':'low','label':'640 × 360'}]}]
        self.store.update(job,state='choosing',options=json.dumps(groups))
        def dismiss():
            dialog=self.window.findChild(QDialog);dialog.reject()
        QTimer.singleShot(50,dismiss);self.window.choose_quality(job)
        self.assertEqual(self.store.get(job)['state'],'choosing')
        def choose():
            dialog=self.window.findChild(QDialog)
            # Closed dialogs may remain as QObject children, select the visible one.
            dialog=next(d for d in self.window.findChildren(QDialog) if d.isVisible())
            dialog.findChild(QListWidget).setCurrentRow(1)
            next(b for b in dialog.findChildren(QPushButton) if b.text()=='下载所选画质').click()
        QTimer.singleShot(50,choose);self.window.choose_quality(job)
        self.assertEqual(self.store.get(job)['state'],'queued')
        self.assertEqual(json.loads(self.store.get(job)['selection']),{'v':'low'})

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.store=Store(self.root/'data');self.store.save_settings({'output_dir':str(self.root/'videos')})
        self.window=MainWindow(self.store,start_worker=False);self.window.show();QTest.qWait(100)

    def tearDown(self):
        # Complete synthetic jobs so shutdown needs no confirmation.
        jobs,_=self.store.list(limit=1000)
        for job in jobs:self.store.update(job['id'],state='done')
        self.window.close();app.processEvents();self.store.close();self.temp.cleanup()

    def test_paste_enqueue_deduplicate_and_cancel(self):
        app.clipboard().setText('分享 https://x.com/i/status/123456789/video/1?s=20')
        self.window.paste();QTest.mouseClick(self.window.download_button,Qt.MouseButton.LeftButton)
        rows,total=self.store.list();self.assertEqual(total,1);self.assertEqual(rows[0]['state'],'queued')
        self.window.input.setPlainText('https://x.com/i/status/123456789');self.window.enqueue()
        self.assertEqual(self.store.list()[1],1)
        self.window.cancel(rows[0]['id']);self.assertEqual(self.store.get(rows[0]['id'])['state'],'cancelled')
        self.window.input.setPlainText('https://youtu.be/AbCd_12-xyz?si=tracking');self.window.enqueue()
        rows,total=self.store.list();self.assertEqual(total,2)
        youtube=next(row for row in rows if 'youtube.com' in row['url'])
        self.assertEqual(youtube['url'],'https://www.youtube.com/watch?v=AbCd_12-xyz')
        self.window.input.setPlainText('https://www.youtube.com/watch?v=AbCd_12-xyz&list=abc');self.window.enqueue()
        self.assertEqual(self.store.list()[1],2)

    def test_settings_persist_and_default_privacy(self):
        self.window.show_page(2);self.assertFalse(self.window.fallback.isChecked())
        self.assertFalse(self.window.vx_fallback.isChecked())
        self.window.fallback.setChecked(True);self.window.proxy_mode.setCurrentIndex(self.window.proxy_mode.findData('manual'))
        self.window.proxy_input.setText('http://127.0.0.1:7890');self.window.save_settings()
        self.assertTrue(self.store.settings()['fallback']);self.assertEqual(self.store.settings()['proxy_mode'],'manual')
        self.assertFalse(self.store.settings()['vx_fallback'])
        self.assertTrue(self.window.proxy_input.isEnabled())
        self.window.fallback.setChecked(False);self.window.save_settings();self.assertFalse(self.store.settings()['fallback'])
        self.window.vx_fallback.setChecked(True);self.window.save_settings()
        self.assertTrue(self.store.settings()['vx_fallback']);self.assertFalse(self.store.settings()['fallback'])
        self.window.load_settings();self.assertTrue(self.window.vx_fallback.isChecked())
        self.window.vx_fallback.setChecked(False);self.window.save_settings();self.assertFalse(self.store.settings()['vx_fallback'])

    def test_history_search_status_paging_and_plaintext_titles(self):
        for i in range(36):
            job,_=self.store.add('https://x.com/i/status/'+str(1000000000+i),self.root/'videos')
            self.store.update(job,state='done',title='<b>fixture</b>' if i==35 else 'Other '+str(i))
        self.window.show_page(1);self.assertEqual(len(self.window.history.cards),30)
        self.window.load_more();self.assertEqual(len(self.window.history.cards),36)
        self.window.search.setText('<b>fixture</b>');app.processEvents();self.window.refresh()
        self.assertEqual(len(self.window.history.cards),1)
        card=next(iter(self.window.history.cards.values()));self.assertEqual(card.title.textFormat(),Qt.TextFormat.PlainText)
        self.window.filter.setCurrentIndex(self.window.filter.findData('failed'));self.window.refresh()
        self.assertEqual(len(self.window.history.cards),0)


if __name__=='__main__':unittest.main()
