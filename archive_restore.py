"""Offline restoration only: all tracker versions must be closed.

Not wired into the desktop UI. The lease excludes current cooperating builds,
not legacy applications or unrelated SQLite clients. Never replace an archive
with outstanding SQLite sidecars.
"""
from datetime import datetime, timezone
from pathlib import Path
import os
import tempfile
from uuid import uuid4

from archive_health import backup_archive, inspect_archive
from instance_lock import InstanceLease


def require_no_sidecars(path):
    for suffix in ('-wal','-shm','-journal'):
        if Path(str(path)+suffix).exists():
            raise ValueError('Live archive has SQLite sidecars. Close all database clients before restoring.')


def validate_candidate(path):
    report=inspect_archive(path)
    if not report['ok']:
        raise ValueError('Selected backup failed validation: '+', '.join(sorted(report['issues'])))
    # Exercise the actual report readers on a disposable snapshot, including
    # optional legacy metadata not covered by the basic integrity checker.
    from history import Archive, review_queue
    archive=Archive(path)
    records=archive.records()
    for identifier,record in records.items():
        if record['kind']=='original':
            review_queue(record['data'])
        archive.summary(identifier,records)
    return report


def restore_offline(source, candidate, recovery_directory):
    """Replace only after validation and recovery; return recovery snapshot path.

    Caller must close every tracker and external database client first.
    A failed replacement leaves the original archive and recovery copy intact.
    """
    source,candidate=Path(source).resolve(),Path(candidate).resolve()
    recovery_directory=Path(recovery_directory).resolve()
    if not source.is_file() or not candidate.is_file():
        raise FileNotFoundError('Current archive or selected backup is missing.')
    if source.samefile(candidate):
        raise ValueError('Cannot restore the archive onto itself.')
    lease=InstanceLease(source)
    if not lease.acquire():
        raise RuntimeError('Close the tracker before restoring history.')
    try:
        require_no_sidecars(source)
        with tempfile.TemporaryDirectory(prefix='.restore-',dir=source.parent) as work:
            staged=backup_archive(candidate,Path(work)/'candidate.sqlite3')
            validate_candidate(staged)
            require_no_sidecars(staged)
            # Do not rotate recovery snapshots or require semantic validity
            # of the current history: it may be precisely what needs recovery.
            recovery_directory.mkdir(parents=True,exist_ok=True)
            stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            recovery=recovery_directory/f'pre-restore-{stamp}-{uuid4().hex}.sqlite3'
            with tempfile.TemporaryDirectory(prefix='.recovery-',dir=recovery_directory) as stage:
                saved=backup_archive(source,Path(stage)/'recovery.sqlite3')
                os.replace(saved,recovery)
            require_no_sidecars(source)
            # Same-volume replacement; candidate and recovery are already
            # flushed by backup_archive. Never delete the current file first.
            os.replace(staged,source)
            return recovery
    finally:
        lease.release()
