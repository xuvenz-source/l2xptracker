"""Measure the actual portable ZIP, not the build environment."""
from collections import defaultdict
from pathlib import PurePosixPath
from zipfile import ZipFile


def package_inventory(path, largest=20):
    """Report compressed and installed file bytes; ZIP headers are separate."""
    groups = defaultdict(lambda: dict(files=0, installed_bytes=0, compressed_bytes=0))
    entries = []
    with ZipFile(path) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            parts = PurePosixPath(entry.filename).parts
            relative = parts[1:]  # single portable installation root
            if relative[:2] == ('_internal', 'updater'):
                group = 'updater'
            elif relative[:2] == ('ocr', 'tessdata'):
                group = 'ocr/tessdata'
            elif relative and relative[0] == 'ocr':
                group = 'ocr/runtime'
            elif relative and relative[0] == '_internal':
                group = 'application/runtime'
            elif relative and relative[0] == 'Third-party notices':
                group = 'notices'
            else:
                group = 'application/root'
            row = dict(path='/'.join(relative), installed_bytes=entry.file_size,
                       compressed_bytes=entry.compress_size)
            entries.append(row)
            counts = groups[group]
            counts['files'] += 1
            counts['installed_bytes'] += entry.file_size
            counts['compressed_bytes'] += entry.compress_size
    totals = {key: sum(group[key] for group in groups.values())
              for key in ('files', 'installed_bytes', 'compressed_bytes')}
    return dict(schema=1, totals=totals, groups=dict(sorted(groups.items())),
                largest_installed=sorted(entries, key=lambda row: (-row['installed_bytes'], row['path']))[:largest],
                largest_compressed=sorted(entries, key=lambda row: (-row['compressed_bytes'], row['path']))[:largest])
