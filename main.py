# Update helper runs before loading Qt and never opens a second application window.
import sys
if __name__ == '__main__' and len(sys.argv) == 3 and sys.argv[1] == '--apply-update':
    from xsave.updates import apply_update
    apply_update(sys.argv[2])
    raise SystemExit(0)

import argparse
import json
import os
from pathlib import Path
import sys
import traceback

from PySide6.QtCore import QLockFile, QTimer, qVersion
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

from xsave.core import Store, parse_video, ACTIVE
from xsave.ui import MainWindow, STYLE, app_icon


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--data-dir',type=Path)
    parser.add_argument('--smoke-test',action='store_true')
    parser.add_argument('--test-quality',choices=('highest','lowest'),default='highest')
    parser.add_argument('--integration-test',metavar='VIDEO_URL')
    args=parser.parse_args()
    if (args.smoke_test or args.integration_test) and not args.data_dir:
        parser.error('Tests require an explicit isolated --data-dir')
    app=QApplication(sys.argv[:1]);app.setApplicationName('XSave');app.setOrganizationName('XSave')
    app.setFont(QFont('Microsoft YaHei UI',10));app.setStyle('Fusion');app.setStyleSheet(STYLE);app.setWindowIcon(app_icon())
    root=args.data_dir or Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local/share')))/'XSaveDesktop'
    root.mkdir(parents=True,exist_ok=True)
    lock=QLockFile(str(root/'instance.lock'));lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(None,'XSave 已在运行','请从任务栏或系统托盘打开已有的 XSave 窗口。');return 0
    def exception_handler(kind,value,tb):
        detail=''.join(traceback.format_exception(kind,value,tb))
        (root/'last-error.log').write_text(detail,encoding='utf-8')
        QMessageBox.critical(None,'XSave 遇到错误',str(value)+'\n\n详情已保存在应用数据目录的 last-error.log。')
    sys.excepthook=exception_handler
    store=Store(root);store.recover()
    window=MainWindow(store,start_worker=not args.smoke_test,enable_updates=not (args.smoke_test or args.integration_test));window.auto_prompt=not bool(args.integration_test or args.smoke_test);window.show()
    if args.smoke_test:
        def smoke():
            window.grab().save(str(root/'smoke-screen.png'))
            (root/'smoke-result.txt').write_text('GUI ready; Qt '+qVersion(),encoding='utf-8')
            window.close()
        QTimer.singleShot(1400,smoke)
    if args.integration_test:
        url=parse_video(args.integration_test)
        if not url:raise ValueError('Invalid integration-test video URL')
        job_id,_=store.add(url,store.settings()['output_dir']);window.worker.wake.set()
        poll=QTimer(window)
        def finish_test():
            job=store.get(job_id)
            if job['state']=='choosing':
                groups=json.loads(job['options']);index=0 if args.test_quality=='highest' else -1
                store.choose(job_id,{g['id']:g['formats'][index]['id'] for g in groups});window.worker.wake.set();return
            if job['state'] in ACTIVE:return
            poll.stop()
            (root/'integration-result.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf-8')
            window.refresh();window.close()
        poll.timeout.connect(finish_test);poll.start(1000)
    result=app.exec();store.close();lock.unlock();return result


if __name__=='__main__':sys.exit(main())
