"""Managed local snapshots. Manual exports and damaged copies are never pruned."""
from datetime import datetime, timezone
from pathlib import Path
import os
import re
import sqlite3
import tempfile
from uuid import uuid4

from archive_health import backup_archive, inspect_archive
from instance_lock import InstanceLease

KEEP=7
NAME=re.compile(r'sessions-[0-9]{8}T[0-9]{12}Z-[0-9a-f]{32}\.sqlite3')


def managed_files(directory):
    return sorted((p for p in Path(directory).resolve().iterdir()
                   if NAME.fullmatch(p.name) and not p.is_symlink() and p.is_file()),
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
            if path.name.startswith('sessions-'+today+'T') and healthy(path):
                return None
        # Publish only after the complete snapshot passes semantic inspection.
        # Keep the staging directory on the same volume for atomic replacement.
        with tempfile.TemporaryDirectory(prefix='.stage-',dir=directory) as stage:
            staged=backup_archive(source,Path(stage)/'snapshot.sqlite3')
            report=inspect_archive(staged)
            if not report['ok']:
                raise ValueError('Archive snapshot failed validation: '+', '.join(sorted(report['issues'])))
            stamp=now.strftime('%Y%m%dT%H%M%S%fZ')
            target=directory/f'sessions-{stamp}-{uuid4().hex}.sqlite3'
            os.replace(staged,target)
        # Always protect the newly published snapshot, even after clock changes.
        remaining=keep-1
        for path in managed_files(directory):
            if path==target or not healthy(path):
                continue
            if remaining:
                remaining-=1
            else:
                try:path.unlink()
                except OSError:pass
        return target
    finally:
        lease.release()
