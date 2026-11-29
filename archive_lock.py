"""Cooperative exclusive lock for archive operations, released on process exit."""
import os
from pathlib import Path
from contextlib import contextmanager
import threading

_guard=threading.RLock()

@contextmanager
def archive_lock(source):
    path=Path(source).resolve().with_suffix('.maintenance.lock')
    with _guard:
        with path.open('a+b') as stream:
            if os.name=='nt':
                import msvcrt
                stream.seek(0,2)
                if stream.tell()==0:
                    stream.write(b'\0')
                    stream.flush()
                stream.seek(0)
                msvcrt.locking(stream.fileno(),msvcrt.LK_LOCK,1)
                try:yield
                finally:
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(),fcntl.LOCK_EX)
                try:yield
                finally:fcntl.flock(stream.fileno(),fcntl.LOCK_UN)
