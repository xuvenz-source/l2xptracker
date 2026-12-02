"""Synthetic checkpoint benchmark. No game, account or existing archive required.

Run from repository root: python benchmark_checkpoints.py
"""
import argparse
import json
import tempfile
from pathlib import Path
from statistics import median
from unittest.mock import patch

from history import Archive
from performance_stats import PerformanceStats


def synthetic_session(count):
    events = [(f'2026-12-02T12:{i % 60:02}:00', 'xp', 'You', 'XP / SP',
               100 + i % 400, 12, 'You have acquired XP and SP.')
              for i in range(count)]
    raw = [(row[0], 'line', row[-1]) for row in events]
    return dict(start='2026-12-02T12:00:00', end='2026-12-02T13:00:00',
                seconds=3600, events=events, raw=raw, gaps=0,
                party_members=[], party_periods=[], sp_anchor=None,
                monster_kills={}, monster_contexts=[], monster_tracking=False,
                consumable_prices={}, loot_prices={}, reviews=[],
                next_review=1, complete=False)


def benchmark(count, repeats=7):
    if count < 0 or not 1 <= repeats <= 256:
        raise ValueError('Require nonnegative event count and 1–256 repeats.')
    data = synthetic_session(count)
    stats = PerformanceStats()
    with tempfile.TemporaryDirectory(prefix='l2-checkpoint-bench-') as directory:
        archive = Archive(Path(directory) / 'synthetic.sqlite3')
        archive.save('synthetic', 'Synthetic benchmark', data)  # warm up
        with patch('history.performance', stats):
            for _ in range(repeats):
                data['seconds'] += 15  # force a real changed checkpoint
                archive.save('synthetic', 'Synthetic benchmark', data)
        restored = archive.records()['synthetic']['data']
        if restored != json.loads(json.dumps(data)):
            raise RuntimeError('Checkpoint round-trip mismatch')
        return dict(events=count, raw_rows=count, repeats=repeats,
                    payload_bytes=len(json.dumps(data, separators=(',', ':')).encode('utf-8')),
                    encode_median_ms=round(median(stats.samples['checkpoint_encode']), 3),
                    commit_median_ms=round(median(stats.samples['checkpoint_commit']), 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--counts', nargs='+', type=int, default=[1000, 10000, 50000, 100000])
    parser.add_argument('--repeats', type=int, default=7)
    args = parser.parse_args()
    print(json.dumps({'scope': 'Synthetic data, actual Archive.save, local temporary database',
                      'results': [benchmark(n, args.repeats) for n in args.counts]}, indent=2))


if __name__ == '__main__':
    main()
