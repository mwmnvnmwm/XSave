# Build with: python -m PyInstaller --noconfirm XSave.spec
from pathlib import Path
import ssl
root=Path(SPECPATH)
datas=[(str(root/'plugins'),'plugins'),(str(root/'assets'),'assets'),(str(root/'licenses'),'licenses')]
# Some build interpreters ship an SSL trust-policy companion file. Preserve it
# beside frozen ssl.py; omitting it prevents SSLContext creation altogether.
ssl_policy=Path(ssl.__file__).with_name('codex-rejected-cas.pem')
if ssl_policy.is_file():
    datas.append((str(ssl_policy),'.'))
# These executables are launched as independent child processes. Keeping them as
# data avoids rewriting or recursively analysing signed upstream binaries.
datas += [(str(p),'vendor') for p in (root/'vendor').iterdir() if p.is_file()]
a=Analysis([str(root/'main.py')],pathex=[str(root)],binaries=[],datas=datas,
           hiddenimports=[],hookspath=[],runtime_hooks=[],
           excludes=['tkinter','PySide6.QtQml','PySide6.QtQuick','PySide6.QtWebEngineCore','PySide6.QtWebEngineWidgets'],
           noarchive=False)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='XSave',debug=False,
        bootloader_ignore_signals=False,strip=False,upx=False,console=False,
        icon=str(root/'assets/xsave.ico'),version=str(root/'version.txt'),
        uac_admin=False)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='XSave')
