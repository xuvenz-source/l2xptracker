"""Local archive backups; never modify or automatically restore the source."""
import os
import sqlite3
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing


def backup_archive(source, directory, keep=7):
    source, directory = Path(source), Path(directory)
    if type(keep) is not int or keep < 1:
        raise ValueError('Keep at least one backup')
    if not source.is_file():
        raise FileNotFoundError(source)
    directory.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.archive-', suffix='.tmp', dir=directory)
    os.close(fd)
    try:
        with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True)) as src:
            with closing(sqlite3.connect(temporary)) as dst:
                src.backup(dst, pages=128, sleep=0.05)
                if dst.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
                    raise ValueError('Backup integrity check failed')
                if not dst.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions'").fetchone():
                    raise ValueError('Missing session archive table')
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        target=directory/f'sessions-{stamp}.sqlite3'
        os.replace(temporary,target)
        backups=sorted(directory.glob('sessions-????????T????????????Z.sqlite3'),reverse=True)
        for old in backups[keep:]:
            try: old.unlink()
            except OSError: pass
        return target
    finally:
        try: os.unlink(temporary)
        except FileNotFoundError: pass


def daily_backup(source, directory, keep=7):
    """Create at most one scheduled backup per UTC calendar day."""
    directory=Path(directory)
    today=datetime.now(timezone.utc).strftime('%Y%m%d')
    if any(directory.glob(f'sessions-{today}T????????????Z.sqlite3')):
        return None
    return backup_archive(source,directory,keep)
