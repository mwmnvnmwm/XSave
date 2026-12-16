"""Official release discovery, verified downloads and transactional desktop updates."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import uuid
from urllib.parse import urlsplit
import requests

API = 'https://api.github.com/repos/mwmnvnmwm/XSave/releases?per_page=50'
BASE = 'https://github.com/mwmnvnmwm/XSave/releases/download/'
TOP = {'XSave.exe', '_internal', 'docs', 'README.md', 'LICENSE', 'THIRD_PARTY.md', 'VALIDATION.md'}
MAX_PACKAGE = 512 * 1024 * 1024


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{1,5}\.\d{1,5}\.\d{1,5}', value):raise ValueError('无效版本号')
    return tuple(map(int, value.split('.')))


def choose_release(rows, current):
    candidates = []
    for release in rows:
        tag = release.get('tag_name', '')
        if release.get('draft') or release.get('prerelease') or not re.fullmatch(r'v\d{1,5}\.\d{1,5}\.\d{1,5}', tag):continue
        number = tag[1:]
        if version(number) <= version(current):continue
        name = f'XSave-Windows-{number}-x64.zip'
        for asset in release.get('assets', []):
            digest = asset.get('digest') or ''
            if (asset.get('name') == name and asset.get('state') == 'uploaded'
                    and asset.get('browser_download_url') == BASE+tag+'/'+name
                    and re.fullmatch(r'sha256:[0-9a-f]{64}', digest)
                    and 0 < asset.get('size', 0) <= MAX_PACKAGE):
                candidates.append({'version':number, 'url':asset['browser_download_url'], 'sha256':digest[7:],
                                   'size':asset['size'], 'notes':str(release.get('body') or '')[:6000]})
    return max(candidates, key=lambda r:version(r['version'])) if candidates else None


def safe_url(url):
    p = urlsplit(url)
    if p.scheme != 'https' or p.username or p.password or p.port is not None or p.hostname not in (
            'api.github.com', 'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com'):
        raise ValueError('更新地址不属于 GitHub 官方下载服务')
    return url


def get(session, url, check):
    for _ in range(6):
        check();response = session.get(safe_url(url), stream=True, allow_redirects=False, timeout=(15, 15))
        if response.status_code in (301, 302, 303, 307, 308):
            from urllib.parse import urljoin
            target = response.headers.get('Location', '');response.close()
            if not target:raise ValueError('更新下载跳转地址缺失')
            url = urljoin(url, target);continue
        try:response.raise_for_status()
        except Exception:response.close();raise
        return response
    raise ValueError('更新下载跳转过多')


def session_for(proxy):
    session = requests.Session();session.trust_env = False
    session.resolve_redirects = lambda *a, **kw: iter(())
    session.proxies = {'http':proxy, 'https':proxy} if proxy else {}
    session.headers.update({'User-Agent':'XSave-Updater', 'Accept':'application/vnd.github+json'})
    return session


def check_release(current, proxy='', check=lambda:None):
    with session_for(proxy) as session, get(session, API, check) as response:
        data = bytearray()
        for chunk in response.iter_content(65536):
            check();data.extend(chunk)
            if len(data) > 4*1024*1024:raise ValueError('更新信息过大')
    rows = json.loads(data)
    if not isinstance(rows, list):raise ValueError('更新信息无效')
    return choose_release(rows, current)


def download(release, root, proxy, check, progress):
    root = Path(root);root.mkdir(parents=True, exist_ok=True)
    # Revalidate all externally persisted metadata before use.
    number = release['version'];version(number)
    expected = BASE+f'v{number}/XSave-Windows-{number}-x64.zip'
    if release['url'] != expected or not re.fullmatch('[0-9a-f]{64}', release['sha256']):raise ValueError('更新信息无效')
    size = release['size']
    if not 0 < size <= MAX_PACKAGE:raise ValueError('更新包大小无效')
    archive = root/(number+'.zip');part = root/(number+'.part')
    if archive.is_file() and archive.stat().st_size == size and digest(archive) == release['sha256']:return archive
    try:
        with session_for(proxy) as session, get(session, expected, check) as response, part.open('wb') as out:
            count = 0;sha = hashlib.sha256()
            for chunk in response.iter_content(256*1024):
                check();count += len(chunk)
                if count > size:raise ValueError('更新包大小不一致')
                sha.update(chunk);out.write(chunk);progress(count, size)
        check()
        if count != size or sha.hexdigest() != release['sha256']:raise ValueError('更新包校验失败，请重新下载')
        part.replace(archive);return archive
    finally:part.unlink(missing_ok=True)


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024), b''):sha.update(chunk)
    return sha.hexdigest()


def extract(archive, destination, check=lambda:None):
    import zipfile
    destination = Path(destination).resolve();destination.mkdir(parents=True, exist_ok=False)
    seen = set();total = 0
    with zipfile.ZipFile(archive) as bundle:
        if len(bundle.infolist()) > 10000:raise ValueError('更新包文件过多')
        for entry in bundle.infolist():
            check();name = entry.filename;parts = PurePosixPath(name).parts
            if (not parts or parts[0] != 'XSave' or '\\' in name or ':' in name or '..' in parts
                    or stat.S_ISLNK(entry.external_attr >> 16)):raise ValueError('更新包路径无效')
            if len(parts) == 1:continue
            if parts[1] not in TOP or name.lower() in seen:raise ValueError('更新包包含未知或重复文件')
            seen.add(name.lower());total += entry.file_size
            if total > 2*1024**3 or entry.file_size > MAX_PACKAGE:raise ValueError('更新包解压大小过大')
            target = destination.joinpath(*parts[1:])
            if not target.resolve().is_relative_to(destination):raise ValueError('更新包路径越界')
            if entry.is_dir():target.mkdir(parents=True, exist_ok=True);continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(entry) as source, target.open('xb') as output:
                while chunk := source.read(256*1024):check();output.write(chunk)
    if not (destination/'XSave.exe').is_file() or not (destination/'_internal').is_dir():raise ValueError('更新包缺少运行文件')
    return destination


def make_plan(archive, release, data_root, target, check=lambda:None):
    data_root = Path(data_root).resolve();target = Path(target).resolve()
    if not (target/'XSave.exe').is_file() or not (target/'_internal').is_dir():raise ValueError('未找到当前程序目录')
    if data_root == target or data_root.is_relative_to(target):raise ValueError('更新数据目录不能位于运行库目录')
    # Probe write permission before closing the application.
    probe = target/('.xsave-write-'+uuid.uuid4().hex);probe.write_bytes(b'');probe.unlink()
    stage_path = data_root/'updates'/('stage-'+uuid.uuid4().hex)
    try:
        stage = extract(archive, stage_path, check)
        manifest = {}
        for p in stage.rglob('*'):
            check()
            if p.is_file():manifest[str(p.relative_to(stage))] = digest(p)
    except Exception:
        if stage_path.exists():shutil.rmtree(stage_path)
        raise
    plan = stage.parent/('plan-'+uuid.uuid4().hex+'.json')
    plan.write_text(json.dumps({'stage':str(stage), 'target':str(target), 'data':str(data_root),
                               'pid':os.getpid(), 'files':manifest, 'version':release['version']}), encoding='utf-8')
    return plan, stage


def replace_files(stage, target, backup):
    """Only distribution-owned top-level items are replaced; rollback restores old files."""
    stage, target, backup = map(lambda p:Path(p).resolve(), (stage, target, backup))
    if stage == target or target in stage.parents or stage in target.parents:raise ValueError('更新目录重叠')
    if not (target/'XSave.exe').is_file() or not (stage/'XSave.exe').is_file():raise ValueError('更新目录缺少程序')
    if backup.exists() or backup.parent != target.parent:raise ValueError('备份目录无效')
    names = [p.name for p in stage.iterdir()]
    if not set(names) <= TOP or '_internal' not in names:raise ValueError('更新目录包含未知文件')
    for name in names:
        for base in (target, stage):
            path = base/name
            if path.is_symlink() or path.is_junction() or (path.exists() and path.resolve().parent != base):raise ValueError('程序目录包含链接，无法自动替换')
    backup.mkdir();moved = [];installed = []
    try:
        for name in names:
            old = target/name
            if old.exists():old.rename(backup/name);moved.append(name)
        for name in names:
            source, output = stage/name, target/name;installed.append(name)
            if source.is_dir():shutil.copytree(source, output)
            else:shutil.copy2(source, output)
    except Exception:
        for name in reversed(installed):
            output = target/name
            if output.resolve().parent != target:raise ValueError('回滚路径越界')
            if output.is_dir():shutil.rmtree(output)
            else:output.unlink(missing_ok=True)
        for name in moved:(backup/name).rename(target/name)
        raise


def validate_plan(plan_path, expected_target=None):
    plan_path = Path(plan_path).resolve();plan = json.loads(plan_path.read_text(encoding='utf-8'))
    stage = Path(plan['stage']).resolve();target = Path(plan['target']).resolve();data = Path(plan['data']).resolve()
    version(plan['version'])
    if stage.parent != data/'updates' or plan_path.parent != stage.parent or not re.fullmatch('stage-[0-9a-f]{32}',stage.name):raise ValueError('更新计划目录无效')
    if expected_target is not None and target != Path(expected_target).resolve():raise ValueError('程序位置已改变，请重新下载更新')
    if not (target/'XSave.exe').is_file() or target == stage or target in stage.parents or stage in target.parents:raise ValueError('目标程序目录无效')
    files = {}
    for file in stage.rglob('*'):
        if file.is_symlink() or file.is_junction():raise ValueError('待安装程序包含链接')
        if file.is_file():files[str(file.relative_to(stage))] = file
    if set(files) != set(plan['files']) or 'XSave.exe' not in files:raise ValueError('待安装程序文件列表不匹配')
    for name,file in files.items():
        if digest(file) != plan['files'][name]:raise ValueError('待安装程序校验失败')
    return plan


def apply_update(plan_path):
    """Runs from the staged new EXE after the old application requests installation."""
    plan_path = Path(plan_path).resolve();plan = json.loads(plan_path.read_text(encoding='utf-8'))
    stage = Path(plan['stage']).resolve();target = Path(plan['target']).resolve();data = Path(plan['data']).resolve()
    if stage.parent != data/'updates' or plan_path.parent != stage.parent:raise ValueError('更新计划目录无效')
    if Path(sys.executable).resolve() != stage/'XSave.exe':raise ValueError('更新助手必须从已校验的新程序运行')
    if not (target/'XSave.exe').is_file() or target == stage or target in stage.parents:raise ValueError('目标程序目录无效')
    import ctypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenProcess(0x00100000, False, int(plan['pid']))
    backup = target.parent/(target.name+'.backup-'+uuid.uuid4().hex[:8])
    exited = not handle and ctypes.get_last_error() in (0,87)
    try:
        if not handle and not exited:raise OSError('无法确认旧版程序退出状态，未安装更新')
        if handle:
            try:exited = kernel.WaitForSingleObject(handle, 60000) == 0
            finally:kernel.CloseHandle(handle)
            if not exited:raise TimeoutError('旧版程序尚未退出，未安装更新')
        validate_plan(plan_path)
        replace_files(stage, target, backup)
        result = {'ok':True,'version':plan['version'],'backup':str(backup)}
    except Exception as error:
        result = {'ok':False,'error':str(error),'backup':str(backup)}
    (data/'update-result.json').write_text(json.dumps(result),encoding='utf-8')
    if exited:
        try:
            process = subprocess.Popen([str(target/'XSave.exe'), '--data-dir', str(data)], cwd=target,
                                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            result['restarted_pid'] = process.pid
            (data/'update-result.json').write_text(json.dumps(result),encoding='utf-8')
        except OSError as error:
            ctypes.windll.user32.MessageBoxW(None, '更新处理已结束，请手动打开 XSave。\n'+str(error), 'XSave 软件更新', 0x10)
