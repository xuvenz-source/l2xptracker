"""Preserve FIFO shutdown while allowing capture to exit after OCR failure."""
from queue import Empty,Full


def signal_end(jobs, exited, timeout=.2):
    """Queue the sentinel after buffered jobs, unless the reader has exited."""
    while exited is None or not exited.is_set():
        try:
            jobs.put(None, timeout=timeout)
            return True
        except Full:
            continue
    return False


def discard_unread_jobs(jobs):
    """After both workers exit, release queued arrays without replaying them.

    The producer and consumer must both be finished. Count physical rows
    only for real capture jobs; the shutdown sentinel is not lost evidence.
    """
    batches=rows=0
    # Use the final queue depth as a bound, not an unbounded retry loop.
    for _ in range(jobs.qsize()):
        try:job=jobs.get_nowait()
        except Empty:break
        if job is None:continue
        pixels=job[1]
        batches+=1;rows+=len(pixels)
    return batches,rows
