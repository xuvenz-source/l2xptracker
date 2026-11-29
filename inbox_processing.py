"""Bound UI work without discarding or reordering queued notifications."""
import queue

MAX_INBOX_ITEMS=128

def drain_inbox(inbox,limit=MAX_INBOX_ITEMS):
    """Yield at most limit messages in FIFO order, leaving the remainder queued.

    Fetch one message at a time; if a handler fails, messages not yet fetched
    remain available. A completion marker cannot overtake preceding events.
    """
    for _ in range(limit):
        try:item=inbox.get_nowait()
        except queue.Empty:return
        yield item
