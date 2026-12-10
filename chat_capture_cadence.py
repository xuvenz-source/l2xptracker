"""Bounded active chat polling policy.

Short configured panels have less scroll overlap. Sample them at 30 Hz
instead of 20 Hz when the OCR queue is healthy. Never accelerate paused
or hidden capture, and retain the existing cadence under backlog.
"""
BASE_INTERVAL=.05
SHORT_INTERVAL=1/30
SHORT_ROWS=8


def capture_interval(row_count,*,configured,confirmed,clipped,backlog):
    if (configured and confirmed and not clipped and type(row_count) is int
            and 3<=row_count<=SHORT_ROWS and type(backlog) is int and 0<=backlog<=1):
        return SHORT_INTERVAL
    return BASE_INTERVAL


def remaining_wait(interval,elapsed):
    return max(0.,interval-max(0.,elapsed))
