"""Exclusive tracker lifetime lease; never delete the lock file."""
import os
from pathlib import Path

class InstanceLease:
    def __init__(self, archive):
        self.path=Path(archive).resolve().with_suffix('.instance.lock')
        self.stream=None

    def acquire(self):
        if self.stream is not None:
            return True
        self.path.parent.mkdir(parents=True,exist_ok=True)
        stream=self.path.open('a+b')
        try:
            if os.name=='nt':
                import msvcrt
                stream.seek(0,2)
                if not stream.tell():
                    stream.write(b'\0')
                    stream.flush()
                stream.seek(0)
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            stream.close()
            return False
        self.stream=stream
        return True

    def release(self):
        if self.stream is not None:
            stream,self.stream=self.stream,None
            stream.close()
