"""Isolate optional presentation work from the tracking and persistence loop."""
import time


class PresentationGuard:
    def __init__(self, on_failure, on_recovery, clock=time.monotonic, retry_seconds=5):
        self.on_failure=on_failure
        self.on_recovery=on_recovery
        self.clock=clock
        self.retry_seconds=retry_seconds
        self.retry_at={}

    @staticmethod
    def _report(callback, *args):
        # Reporting is best-effort: a broken log sink or UI notification
        # must not turn an optional presentation outage into a tracking fault.
        try:
            callback(*args)
        except Exception:
            pass

    def run(self, name, callback, *args, **kwargs):
        """Return False on failure/cooldown; report once per uninterrupted outage."""
        if name in self.retry_at and self.clock()<self.retry_at[name]:
            return False
        try:
            callback(*args, **kwargs)
        except Exception as exc:
            first=name not in self.retry_at
            self.retry_at[name]=self.clock()+self.retry_seconds
            if first:
                self._report(self.on_failure, name, exc)
            return False
        if name in self.retry_at:
            del self.retry_at[name]
            self._report(self.on_recovery, name)
        return True
