"""Managed local snapshots. Manual exports and damaged copies are never pruned."""
from datetime import datetime, timezone
from pathlib import Path
import os
import re
import sqlite3
import stat
import tempfile
from uuid import uuid4

from archive_health import _snapshot_into_empty_file, inspect_archive, sqlite_sidecars
from instance_lock import InstanceLease

KEEP=7
NAME=re.compile(r'sessions-[0-9]{8}T[0-9]{12}Z-[0-9a-f]{32}\.sqlite3')


def file_identity(path):
    """Reject non-ordinary, hard-linked or reparse-point backup files."""
    try:
        info=path.lstat()
        if sqlite_sidecars(path):return None
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink!=1
                or getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0)):
            return None
        return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
    except OSError:
        return None


def managed_files(directory):
    return sorted((p for p in Path(directory).resolve().iterdir()
                   if NAME.fullmatch(p.name) and file_identity(p) is not None),
                  key=lambda p:p.name,reverse=True)


def healthy(path):
    try:
        return inspect_archive(path)['ok']
    except (OSError,sqlite3.Error,ValueError,TypeError,RecursionError):
        return False


def daily_backup(source,directory,keep=KEEP):
    if type(keep) is not int or keep<1:
        raise ValueError('Retain at least one healthy snapshot.')
    source,directory=Path(source).resolve(),Path(directory).resolve()
    if source.parent==directory:
        raise ValueError('Choose a separate managed backup directory.')
    directory.mkdir(parents=True,exist_ok=True)
    lease=InstanceLease(directory/'managed.sqlite3')
    if not lease.acquire():
        return None
    try:
        now=datetime.now(timezone.utc)
        today=now.strftime('%Y%m%d')
        for path in managed_files(directory):
            if not path.name.startswith('sessions-'+today+'T'):continue
            identity=file_identity(path)
            if identity is not None and healthy(path) and file_identity(path)==identity:
                return None
        # Publish only after the complete snapshot passes semantic inspection.
        # Keep the staging directory on the same volume for atomic replacement.
        with tempfile.TemporaryDirectory(prefix='.stage-',dir=directory) as stage:
            # This directory is private and on the destination volume.
            # Build directly into its empty file instead of making a
            # second full-size copy through the manual export path.
            fd,name=tempfile.mkstemp(prefix='snapshot-',suffix='.sqlite3',dir=stage)
            os.close(fd);staged=Path(name)
            _snapshot_into_empty_file(source,staged)
            report=inspect_archive(staged)
            if not report['ok']:
                raise ValueError('Archive snapshot failed validation: '+', '.join(sorted(report['issues'])))
            stamp=now.strftime('%Y%m%dT%H%M%S%fZ')
            target=directory/f'sessions-{stamp}-{uuid4().hex}.sqlite3'
            if sqlite_sidecars(staged) or sqlite_sidecars(target) or target.exists() or target.is_symlink():
                raise ValueError('Managed backup staging or destination is no longer safe.')
            with staged.open('r+b') as stream:os.fsync(stream.fileno())
            os.replace(staged,target)
        # Always protect the newly published snapshot, even after clock changes.
        remaining=keep-1
        for path in managed_files(directory):
            if path==target:continue
            identity=file_identity(path)
            if identity is None or not healthy(path) or file_identity(path)!=identity:
                continue
            if remaining:
                remaining-=1
            else:
                try:
                    # External edits are not coordinated by the maintenance
                    # lease. Preserve a changed file rather than pruning it.
                    if file_identity(path)==identity:path.unlink()
                except OSError:pass
        return target
    finally:
        lease.release()
