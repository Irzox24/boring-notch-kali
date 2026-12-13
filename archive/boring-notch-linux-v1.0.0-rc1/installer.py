#!/usr/bin/env python3
"""Transactional per-user installer, rollback and safe uninstaller."""
import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / 'release-manifest.json'
INSTALL_MARK = '.bn-v1.0-install.json'
SERVICE_MARK = 'service-install.json'


def load_manifest():
    data = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if data.get('version') != '1.0.0-rc1' or not isinstance(data.get('files'), dict) or not isinstance(data.get('baseline'), dict):
        raise ValueError('Release manifest is invalid')
    for group in ('files', 'baseline', 'cleanup'):
        for name, value in data[group].items():
            if Path(name).name != name or not isinstance(value, str) or len(value) != 64:
                raise ValueError('Unsafe or invalid file entry in release manifest')
    return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic_copy(src, dst, mode=None):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.bn-v1-', dir=dst.parent)
    try:
        with os.fdopen(fd, 'wb') as out, open(src, 'rb') as inp:
            shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
        if mode is None:
            mode = Path(src).stat().st_mode & 0o777
        os.chmod(tmp, mode)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def atomic_bytes(dst, data, mode=0o600):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.bn-v1-', dir=dst.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            os.fchmod(f.fileno(), mode)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def default_target():
    legacy = Path.home() / 'Projects' / 'boring-notch-linux-v0.5-alpha'
    if legacy.is_dir():
        return legacy
    return Path.home() / '.local' / 'opt' / 'boring-notch-linux'


def safe_target(value):
    target = Path(value).expanduser()
    if not target.is_absolute():
        raise ValueError('Installation target must be an absolute path')
    if target.is_symlink():
        raise ValueError('Refusing a symlink installation target')
    target = target.resolve(strict=False)
    home = Path.home().resolve()
    if target == home or target == Path('/') or home not in target.parents:
        raise ValueError('Installation target must be a directory below your home folder')
    return target


def running(target):
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if proc.stat().st_uid != os.getuid() or (proc / 'cwd').resolve() != target:
                continue
            args = (proc / 'cmdline').read_bytes().split(b'\0')
            if any(a.rsplit(b'/', 1)[-1] == b'notch.py' for a in args):
                return True
        except (OSError, RuntimeError):
            continue
    return False


def read_install_mark(target):
    path = target / INSTALL_MARK
    if not path.is_file() or path.is_symlink():
        raise ValueError('No valid v1.0 installation marker found')
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('root') != str(target) or data.get('version') != '1.0.0-rc1':
        raise ValueError('Installation marker belongs to another location or version')
    return data


def verify_installed(target, mark):
    for name, expected in mark['installed'].items():
        path = target / name
        if not path.is_file() or path.is_symlink() or digest(path.read_bytes()) != expected:
            return False
    return True


def install_code(target, manifest):
    if running(target):
        raise ValueError('Close Boring Notch before updating (right-click or manage.sh stop)')
    mark_path = target / INSTALL_MARK
    if mark_path.exists() or mark_path.is_symlink():
        mark = read_install_mark(target)
        if verify_installed(target, mark):
            print('CODE_INSTALL_OK: v1.0.0-rc1 already installed')
            return False
        raise ValueError('Installed files were modified; refusing to overwrite them')

    existed = target.exists()
    if existed and (not target.is_dir() or target.is_symlink()):
        raise ValueError('Installation target is not a regular directory')
    target.mkdir(parents=True, exist_ok=True)

    baseline = manifest['baseline']
    copy_files = manifest['files']
    present_baseline = {n for n in baseline if (target / n).exists()}
    if present_baseline:
        missing = set(baseline) - present_baseline
        mismatch = [n for n, h in baseline.items() if not (target / n).is_file() or (target / n).is_symlink() or digest((target / n).read_bytes()) != h]
        if mismatch or missing:
            raise ValueError('Existing source is not the verified v0.9.5 baseline. No files changed. Update to v0.9.5 first or inspect: ' + ', '.join(sorted(set(mismatch) | missing)[:8]))
        base_version = '0.9.5'
    else:
        unrelated = [p.name for p in target.iterdir() if p.name not in ('.DS_Store',)]
        if unrelated:
            raise ValueError('Target directory is not empty and is not a recognized Boring Notch installation')
        base_version = 'fresh'

    stamp = time.strftime('%Y%m%d-%H%M%S') + f'-{time.time_ns() % 1000000:06d}'
    backup = target / f'.bn-v1.0-backup.{stamp}'
    old_files = []
    if base_version != 'fresh':
        backup.mkdir(mode=0o700)
        for name in baseline:
            src = target / name
            atomic_copy(src, backup / name)
            old_files.append(name)

    installed = {}
    removed_obsolete = {}
    try:
        for name, expected in copy_files.items():
            src = HERE / name
            if not src.is_file() or src.is_symlink() or digest(src.read_bytes()) != expected:
                raise ValueError(f'Release package integrity check failed: {name}')
        for name in copy_files:
            atomic_copy(HERE / name, target / name)
            installed[name] = copy_files[name]
        manifest_hash = digest(MANIFEST.read_bytes())
        atomic_copy(MANIFEST, target / 'release-manifest.json')
        installed['release-manifest.json'] = manifest_hash
        for name, expected in baseline.items():
            if name not in copy_files and (target / name).exists():
                path = target / name
                if path.is_symlink() or not path.is_file() or digest(path.read_bytes()) != expected:
                    raise ValueError(f'Refusing to remove modified obsolete file: {name}')
                path.unlink()
                removed_obsolete[name] = expected
        if any(not (target / n).is_file() or digest((target / n).read_bytes()) != h for n, h in installed.items()):
            raise RuntimeError('Installed file verification failed')
        mark = {
            'version': '1.0.0-rc1', 'root': str(target), 'base_version': base_version,
            'backup': backup.name if base_version != 'fresh' else None,
            'old_files': old_files, 'base_hashes': {n: baseline[n] for n in old_files},
            'removed_obsolete': removed_obsolete, 'installed': installed,
            'installed_at': int(time.time())
        }
        atomic_bytes(mark_path, (json.dumps(mark, indent=2) + '\n').encode())
    except Exception:
        for name in installed:
            (target / name).unlink(missing_ok=True)
        if base_version != 'fresh' and backup.is_dir():
            for name in old_files:
                atomic_copy(backup / name, target / name)
            for name in removed_obsolete:
                atomic_copy(backup / name, target / name)
            shutil.rmtree(backup, ignore_errors=True)
        raise
    print(f'CODE_INSTALL_OK: v1.0.0-rc1 ({base_version} -> v1.0.0-rc1)')
    if backup.exists():
        print('CODE_BACKUP:', backup)
    return True


def rollback_code(target):
    if running(target):
        raise ValueError('Close Boring Notch before rollback')
    mark = read_install_mark(target)
    if not verify_installed(target, mark):
        raise ValueError('Installed files changed; refusing rollback')
    backup = target / mark['backup'] if mark.get('backup') else None
    if backup is not None:
        if backup.is_symlink() or backup.resolve().parent != target or not backup.is_dir():
            raise ValueError('Code backup is missing or unsafe')
        for name in mark['old_files']:
            src = backup / name
            if not src.is_file() or digest(src.read_bytes()) != mark['base_hashes'][name]:
                raise ValueError('Code backup verification failed')
        for name in mark['old_files']:
            atomic_copy(backup / name, target / name)
        for name in mark['installed']:
            if name not in mark['old_files']:
                (target / name).unlink(missing_ok=True)
        for name, expected in mark['removed_obsolete'].items():
            atomic_copy(backup / name, target / name)
        shutil.rmtree(backup)
        result = mark['base_version']
    else:
        for name, expected in mark['installed'].items():
            path = target / name
            if path.exists() and path.is_file() and digest(path.read_bytes()) == expected:
                path.unlink()
        result = 'fresh-install-removed'
    (target / INSTALL_MARK).unlink(missing_ok=True)
    print('CODE_ROLLBACK_OK:', result)


def service_marker_path():
    config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return config / 'boring-notch' / SERVICE_MARK


def service_paths():
    config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    return {
        'audio': config / 'systemd/user/boring-notch-audio.service',
        'ui': config / 'systemd/user/boring-notch-standalone.service',
        'desktop': config / 'autostart/boring-notch.desktop',
        'menu': data / 'applications/boring-notch-linux.desktop'
    }


def old_snapshot_bytes(snap):
    if not snap:
        return b''
    return base64.b64decode(snap.get('data', ''))


def cleanup_restored_legacy(target, service_mark):
    """Remove only restored legacy launchers/services that point into the removed tree."""
    if not service_mark:
        return
    p = service_paths()
    removed_unit = False
    old = service_mark.get('old', {})
    for key in ('desktop', 'menu'):
        snap = old.get(key)
        raw = old_snapshot_bytes(snap)
        path = p[key]
        if snap and str(target).encode() in raw and b'Boring Notch' in raw and path.is_file() and not path.is_symlink() and path.read_bytes() == raw:
            path.unlink()
            print('REMOVED_OLD_LAUNCHER:', path)
    snap = old.get('audio')
    raw = old_snapshot_bytes(snap)
    audio = p['audio']
    if snap and str(target).encode() in raw and b'audio_bridge.py' in raw and audio.is_file() and not audio.is_symlink() and audio.read_bytes() == raw:
        subprocess.run(['systemctl', '--user', 'stop', 'boring-notch-audio.service'], check=False, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        audio.unlink()
        removed_unit = True
        print('REMOVED_OLD_AUDIO_UNIT:', audio)
    if removed_unit:
        subprocess.run(['systemctl', '--user', 'daemon-reload'], check=False, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def purge_user_data():
    config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'boring-notch'
    state = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state') / 'boring-notch'
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'boring-notch'
    for path in (config, state, data):
        if path.is_symlink():
            raise ValueError(f'Refusing to purge symlinked user data: {path}')
        if path.exists():
            shutil.rmtree(path)
            print('PURGED_USER_DATA:', path)


def uninstall(target, keep_code=False, purge_data=False, yes=False):
    if running(target):
        raise ValueError('Close Boring Notch before uninstalling (right-click or manage.sh stop)')
    if keep_code and purge_data:
        raise ValueError('--purge-data cannot be combined with --keep-code')
    if purge_data and not yes:
        if not sys.stdin.isatty():
            raise ValueError('Use --yes with --purge-data in non-interactive mode')
        answer = input('Type DELETE to permanently remove Boring Notch settings, calendar and Shelf data: ')
        if answer != 'DELETE':
            raise ValueError('User data purge cancelled')
    mark = read_install_mark(target)
    if not verify_installed(target, mark):
        raise ValueError('Installed files changed; refusing uninstall')
    service_mark_path = service_marker_path()
    service_mark = None
    if service_mark_path.is_file() and not service_mark_path.is_symlink():
        service_mark = json.loads(service_mark_path.read_text(encoding='utf-8'))
        if service_mark.get('root') != str(target):
            raise ValueError('Managed service marker points to another installation')
        subprocess.run([str(target / 'manage.sh'), 'uninstall'], check=True, timeout=45)
        print('SERVICE_INTEGRATION_REMOVED')
    else:
        p = service_paths()
        for key in ('ui', 'menu', 'desktop'):
            path = p[key]
            if path.is_file() and not path.is_symlink() and str(target).encode() in path.read_bytes():
                raise ValueError(f'Untracked launcher points to this installation: {path}; inspect before uninstall')
        audio_path = p['audio']
        if audio_path.is_file() and not audio_path.is_symlink() and str(target).encode() in audio_path.read_bytes():
            raise ValueError(f'Untracked audio unit points to this installation: {audio_path}; inspect before uninstall')
    if keep_code:
        print('UNINSTALL_OK: service integration removed; application code and user data retained')
        return
    cleanup_restored_legacy(target, service_mark)
    # Remove only files whose hashes still match this release. Modified files are retained.
    removed = 0
    for name, expected in mark['installed'].items():
        path = target / name
        if not path.exists():
            continue
        if path.is_symlink() or not path.is_file() or digest(path.read_bytes()) != expected:
            print('PRESERVED_MODIFIED_FILE:', path)
            continue
        path.unlink()
        removed += 1
    backup = target / mark['backup'] if mark.get('backup') else None
    if backup and backup.is_dir() and not backup.is_symlink():
        shutil.rmtree(backup)
    (target / INSTALL_MARK).unlink(missing_ok=True)
    cleanup = load_manifest().get('cleanup', {})
    for name, expected in cleanup.items():
        path = target / name
        if path.exists() and not path.is_symlink() and path.is_file() and digest(path.read_bytes()) == expected:
            path.unlink()
            removed += 1
    if purge_data:
        purge_user_data()
    cache = target / '__pycache__'
    if cache.is_dir() and not cache.is_symlink():
        entries = list(cache.iterdir())
        if all(entry.is_file() and not entry.is_symlink() and entry.suffix == '.pyc' for entry in entries):
            shutil.rmtree(cache)
    try:
        target.rmdir()
    except OSError:
        pass
    print(f'UNINSTALL_OK: removed {removed} application files; user data ' + ('purged' if purge_data else 'preserved'))


def run_manage(target, command):
    return subprocess.run([str(target / 'manage.sh'), command], check=True)


def main():
    parser = argparse.ArgumentParser(description='Boring Notch Linux v1.0 installer')
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('install', 'rollback', 'uninstall'):
        q = sub.add_parser(name)
        q.add_argument('--target', default=str(default_target()))
        if name == 'install':
            q.add_argument('--no-services', action='store_true')
            q.add_argument('--no-start', action='store_true')
        if name == 'uninstall':
            q.add_argument('--keep-code', action='store_true')
            q.add_argument('--purge-data', action='store_true')
            q.add_argument('--yes', action='store_true')
    args = parser.parse_args()
    target = safe_target(args.target)
    manifest = load_manifest()
    if args.command == 'install':
        changed = install_code(target, manifest)
        if args.no_services:
            print('INSTALL_OK: code only; services were not changed')
            return
        try:
            run_manage(target, 'install')
        except Exception:
            if changed:
                try:
                    rollback_code(target)
                except Exception as err:
                    print('CODE_ROLLBACK_INCOMPLETE:', err, file=sys.stderr)
            raise
        if not args.no_start:
            if os.environ.get('WAYLAND_DISPLAY') and os.environ.get('XDG_SESSION_TYPE', 'wayland') == 'wayland':
                try:
                    run_manage(target, 'start')
                except Exception as err:
                    print('INSTALL_WARNING: service installed but UI did not start:', err, file=sys.stderr)
                    print('Start manually with: bash manage.sh start')
            else:
                print('INSTALL_WARNING: run bash manage.sh start from the KDE Wayland session')
        print('INSTALL_OK: Boring Notch Linux v1.0.0 RC1')
        print('Installation:', target)
    elif args.command == 'rollback':
        rollback_code(target)
    else:
        uninstall(target, args.keep_code, args.purge_data, args.yes)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        print('INSTALLER_ERROR:', exc, file=sys.stderr)
        sys.exit(1)
