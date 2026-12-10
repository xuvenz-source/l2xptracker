"""Install a validated standalone icon ZIP without touching history or manual icons."""
import hashlib
import json
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path
from inventory_tiles import (CATALOGUE_CHRONICLES, CATALOGUE_MANIFEST_LIMIT,
                             ICON_FILE_LIMIT, icon_key, _read_bounded, _atomic_bytes)
from compile_item_icons import checked_png

ZIP_LIMIT=100*1024*1024
TOTAL_LIMIT=200*1024*1024
PROVENANCE_LIMIT=8*1024*1024
MAX_MEMBERS=12000
ICON=re.compile(r'icon-[a-f0-9]{64}\.png\Z')


def strict_json(raw):
    def pairs(items):
        value={}
        for k,v in items:
            if k in value:raise ValueError('Duplicate catalogue JSON key')
            value[k]=v
        return value
    return json.loads(raw.decode('utf-8'),object_pairs_hook=pairs)


def _verified_zip(source):
    """Verify the exact open ZIP stream against the adjacent checksum."""
    source=Path(source)
    sidecar=_read_bounded(source.with_name(source.name+'.sha256'),4096).decode('ascii').strip()
    match=re.fullmatch(r'([a-fA-F0-9]{64})[ \t]+\*?'+re.escape(source.name),sidecar)
    if not match:raise ValueError('Invalid or mismatched ZIP checksum file')
    stream=source.open('rb')
    try:
        digest=hashlib.sha256();size=0
        while True:
            data=stream.read(1024*1024)
            if not data:break
            size+=len(data)
            if size>ZIP_LIMIT:raise ValueError('Icon ZIP exceeds size limit')
            digest.update(data)
        if not size or digest.hexdigest()!=match[1].lower():
            raise ValueError('Icon ZIP checksum mismatch')
        stream.seek(0)
        return stream
    except BaseException:
        stream.close();raise


def install_icon_pack(source,root):
    """Validate all members, stage under a fresh directory, activate last.

    Never extract arbitrary archive paths; write only validated filenames.
    Previous catalogue and manual mappings are preserved even on failure.
    """
    root=Path(root).resolve()
    staged=None
    try:
        with _verified_zip(source) as stream,zipfile.ZipFile(stream) as z:
            entries=z.infolist()
            if not 3<=len(entries)<=MAX_MEMBERS:raise ValueError('Invalid icon ZIP member count')
            if sum(x.file_size for x in entries)>TOTAL_LIMIT:raise ValueError('Icon ZIP exceeds expanded size limit')
            members={}
            for entry in entries:
                name=entry.filename
                if (name in members or entry.is_dir() or entry.flag_bits&1
                        or stat.S_ISLNK(entry.external_attr>>16)):
                    raise ValueError('Duplicate, encrypted or unsafe ZIP member')
                members[name]=entry
            def read(name,limit):
                info=members.get(name)
                if info is None or not 0<info.file_size<=limit:
                    raise ValueError('Missing or oversized catalogue member: '+name)
                with z.open(info) as member:
                    raw=member.read(limit+1)
                if len(raw)!=info.file_size or len(raw)>limit:raise ValueError('Invalid catalogue member size')
                return raw
            active=strict_json(read('active-catalogue.json',4096))
            if not isinstance(active,dict) or set(active)!= {'chronicle'} or active['chronicle'] not in CATALOGUE_CHRONICLES:
                raise ValueError('Invalid catalogue chronicle')
            chronicle=active['chronicle'];prefix=f'catalogue/{chronicle}/'
            manifest_raw=read(prefix+'manifest.json',CATALOGUE_MANIFEST_LIMIT)
            provenance_raw=read(prefix+'provenance.json',PROVENANCE_LIMIT)
            manifest=strict_json(manifest_raw);provenance=strict_json(provenance_raw)
            if not isinstance(manifest,dict) or not manifest or not isinstance(provenance,dict):
                raise ValueError('Invalid icon catalogue metadata')
            seen=set()
            for name,file in manifest.items():
                if (not name.strip() or len(name)>256 or icon_key(name) in seen
                        or not isinstance(file,str) or not ICON.fullmatch(file)):
                    raise ValueError('Invalid or ambiguous item mapping')
                seen.add(icon_key(name))
            records=provenance.get('records')
            if (provenance.get('source')!='https://l2hub.info' or provenance.get('chronicle')!=chronicle
                    or type(provenance.get('mapped_names')) is not int or provenance['mapped_names']!=len(manifest)
                    or not isinstance(records,list) or len(records)!=provenance.get('item_records')):
                raise ValueError('Inconsistent catalogue provenance')
            files=set();unavailable=set();missing_count=0;missing_urls=set()
            for record in records:
                if not isinstance(record,dict) or 'file' not in record:raise ValueError('Invalid artwork record')
                if record['file'] is None:
                    name=record.get('name');url=record.get('icon_url')
                    if (record.get('missing_http_status') not in (404,410) or not isinstance(name,str) or not name.strip()
                            or not isinstance(url,str) or not url.startswith('https://l2hub.info/s/icons/')):
                        raise ValueError('Invalid missing artwork record')
                    unavailable.add(icon_key(name));missing_count+=1;missing_urls.add(url)
                    continue
                if not isinstance(record['file'],str) or not ICON.fullmatch(record['file']):raise ValueError('Invalid artwork record')
                files.add(record['file'])
            if (seen & unavailable or missing_count!=provenance.get('unavailable_item_records',0)
                    or len(missing_urls)!=provenance.get('unavailable_icon_urls',0)
                    or len(unavailable)!=provenance.get('unavailable_names',0)):
                raise ValueError('Inconsistent missing artwork provenance')
            if (not set(manifest.values())<=files or len(files)!=provenance.get('unique_images')
                    or set(members)!={'active-catalogue.json',prefix+'manifest.json',prefix+'provenance.json',*(prefix+n for n in files)}):
                raise ValueError('Unexpected or missing artwork members')
            root.mkdir(parents=True,exist_ok=True)
            parent=root/'catalogue'
            parent.mkdir(exist_ok=True)
            if parent.is_symlink() or parent.resolve().parent!=root:raise ValueError('Unsafe catalogue directory')
            staged=Path(tempfile.mkdtemp(prefix='pack-',dir=parent))
            for name in sorted(files):
                raw=checked_png(read(prefix+name,ICON_FILE_LIMIT))
                if hashlib.sha256(raw).hexdigest()!=name[5:-4]:raise ValueError('Artwork content hash mismatch')
                (staged/name).write_bytes(raw)
            (staged/'manifest.json').write_bytes(manifest_raw)
            (staged/'provenance.json').write_bytes(provenance_raw)
            # Commit point. No old active pack is deleted or overwritten.
            _atomic_bytes(root/'active-catalogue.json',(json.dumps({'chronicle':chronicle,'pack':staged.name})+'\n').encode())
            staged=None
            return dict(chronicle=chronicle,mapped_names=len(manifest),unique_images=len(files))
    finally:
        if staged is not None:shutil.rmtree(staged,ignore_errors=True)
