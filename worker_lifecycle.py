"""Preserve FIFO shutdown while allowing capture to exit after OCR failure."""
from queue import Full


def signal_end(jobs, exited, timeout=.2):
    """Queue the sentinel after buffered jobs, unless the reader has exited."""
    while exited is None or not exited.is_set():
        try:
            jobs.put(None, timeout=timeout)
            return True
        except Full:
            continue
    return False
