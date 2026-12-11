"""Research-only shared capture delivery. One owner thread, no live events.

Consumers can run at different cadences, but every delivery in a poll comes
from one source batch. A baseline is not an event. Latest-only capture cannot
promise that intermediate chat lines or target changes were observed.
"""
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class Delivery:
    status: str
    sequence: int | None = None
    generation: int | None = None
    received_at: float | None = None
    source_tick: int | None = None
    skipped: int = 0
    crops: object = None


class SharedCaptureReader:
    """Single-owner dispatcher for a fixed, already calibrated source.

    The source is started/stopped by its controller. This reader does not
    open another capture, retain pixels, call recognizers, or fall back to MSS.
    """
    def __init__(self, source, groups):
        if not isinstance(groups, dict) or not groups:
            raise ValueError('Consumer groups required')
        self.groups = {}
        for name, regions in groups.items():
            if (not isinstance(name, str) or not name
                    or not isinstance(regions, (tuple, list)) or not regions
                    or any(not isinstance(r, str) or not r for r in regions)
                    or len(set(regions)) != len(regions)):
                raise ValueError('Invalid consumer group')
            self.groups[name] = tuple(regions)
        self.required = frozenset(r for group in self.groups.values() for r in group)
        self.source = source
        self.reset()

    def reset(self):
        self.cursors = {}
        self.epochs = {}
        self.generation = None
        self.last_sequence = None

    def poll(self, due=None, *, paused=False):
        """Return one result per due consumer; poll source at most once.

        Call regularly even when no consumer is due to observe invalidation.
        A global generation change or unavailable poll resets all consumers.
        Explicitly unavailable regions reset only their dependent consumers. A consumer's skipped count is not a lost-event count.
        """
        names = tuple(self.groups) if due is None else tuple(due)
        if len(set(names)) != len(names) or any(n not in self.groups for n in names):
            raise ValueError('Unknown or repeated consumer')
        def unavailable(status):
            self.reset()
            return {name: Delivery(status) for name in names}
        if paused:
            return unavailable('paused')
        try:
            batch = self.source.read()
            if batch is None:
                return unavailable('unavailable')
            missing=batch.unavailable
            if missing.intersection(batch.crops) or not self.required.issubset(set(batch.crops)|missing):
                return unavailable('unavailable')
            if self.generation != batch.generation:
                self.reset()
                self.generation = batch.generation
            elif self.last_sequence is not None and batch.sequence < self.last_sequence:
                return unavailable('unavailable')
            self.last_sequence = batch.sequence
            # Observe local continuity even for consumers that are not due.
            # Epochs also detect an unavailable/recovered interval between polls.
            for name, regions in self.groups.items():
                epochs=tuple(batch.region_epochs.get(r,0) for r in regions)
                if self.epochs.get(name)!=epochs or missing.intersection(regions):
                    self.cursors.pop(name,None)
                self.epochs[name]=epochs
            result = {}
            for name in names:
                if missing.intersection(self.groups[name]):
                    result[name]=Delivery('unavailable')
                    continue
                previous = self.cursors.get(name)
                if previous == batch.sequence:
                    result[name] = Delivery('no_new_frame')
                    continue
                status = 'baseline' if previous is None else 'new_frame'
                skipped = 0 if previous is None else batch.sequence - previous - 1
                crops = MappingProxyType({r: batch.crops[r] for r in self.groups[name]})
                result[name] = Delivery(status, batch.sequence, batch.generation,
                                        batch.received_at, batch.source_tick, skipped, crops)
                self.cursors[name] = batch.sequence
            return result
        except Exception:
            return unavailable('unavailable')
