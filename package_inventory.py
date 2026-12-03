"""Measure the actual portable ZIP, not the build environment."""
from collections import defaultdict
import hashlib
from pathlib import PurePosixPath
from zipfile import ZipFile


def duplicate_inventory(archive,minimum_bytes=4096):
    """Audit identical payloads only. Never infer that a file is removable.

    Size and CRC prefilter candidates; SHA-256 verifies uncompressed content
    in bounded chunks. The audit is build-only, not a runtime dependency.
    """
    candidates=defaultdict(list)
    for entry in archive.infolist():
        if not entry.is_dir() and entry.file_size>=minimum_bytes:
            candidates[(entry.file_size,entry.CRC)].append(entry)
    groups=[]
    for entries in candidates.values():
        if len(entries)<2:continue
        identical=defaultdict(list)
        for entry in entries:
            digest=hashlib.sha256()
            with archive.open(entry) as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b''):
                    digest.update(chunk)
            identical[digest.hexdigest()].append(entry)
        for same in identical.values():
            if len(same)<2:continue
            paths=sorted('/'.join(PurePosixPath(e.filename).parts[1:]) for e in same)
            groups.append(dict(paths=paths,bytes_per_file=same[0].file_size,
                               repeated_installed_bytes=(len(same)-1)*same[0].file_size,
                               repeated_compressed_bytes=sum(e.compress_size for e in same)-max(e.compress_size for e in same)))
    groups.sort(key=lambda row:(-row['repeated_installed_bytes'],row['paths']))
    return dict(minimum_bytes=minimum_bytes,groups=groups,
                repeated_installed_bytes=sum(g['repeated_installed_bytes'] for g in groups),
                repeated_compressed_bytes=sum(g['repeated_compressed_bytes'] for g in groups),
                note='Identical payloads may be required at different paths. These are not safe removal estimates.')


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
        duplicates=duplicate_inventory(archive)
    totals = {key: sum(group[key] for group in groups.values())
              for key in ('files', 'installed_bytes', 'compressed_bytes')}
    return dict(schema=1, totals=totals, groups=dict(sorted(groups.items())),duplicates=duplicates,
                largest_installed=sorted(entries, key=lambda row: (-row['installed_bytes'], row['path']))[:largest],
                largest_compressed=sorted(entries, key=lambda row: (-row['compressed_bytes'], row['path']))[:largest])
