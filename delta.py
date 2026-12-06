"""File-level delta archives. All target bytes are verified before use."""
import hashlib,json,os,re,shutil,stat,tempfile,zipfile
from pathlib import Path
from version import APP_NAME
from updater import valid_part,extract_portable,validate_install,register_tree_path,MAX_UNPACKED

MANIFEST='L2Tracker.delta.json'
def delta_name(base,target):return f'L2_Legacy_Tracker_v{base}_to_v{target}_Windows_x64_Delta.zip'

def digest(path):
    with path.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()

def safe_path(root,name):
    if not isinstance(name,str) or not all(valid_part(p) for p in name.split('/')):
        raise ValueError('Unsafe delta path')
    path=root.joinpath(*name.split('/'))
    # Reject symbolic links, junctions and paths escaping the staging/install root.
    for p in (path,*path.parents):
        if p==root:break
        if p.is_symlink() or getattr(p,'is_junction',lambda:False)():raise ValueError('Unsafe delta link')
    if not path.resolve().is_relative_to(root.resolve()):raise ValueError('Unsafe delta path')
    return path

def inventory(root):
    result={}
    # Prune local diagnostics before descending, rather than enumerating
    # the entire evidence archive only to discard every entry.
    nodes={}
    for folder,dirs,files in os.walk(root,followlinks=False,onerror=lambda e:(_ for _ in ()).throw(e)):
        parent=Path(folder)
        if parent==root:
            dirs[:]=[d for d in dirs if d.casefold()!='diagnostics']
            files=[f for f in files if f.casefold()!='diagnostics']
        for entry in dirs+files:
            path=parent/entry
            name=path.relative_to(root).as_posix()
            safe_path(root,name)
            directory=entry in dirs
            register_tree_path(nodes,name.split('/'),directory)
            if directory:continue
            if not path.is_file() or name.casefold()==MANIFEST.casefold():raise ValueError('Invalid installation file')
            result[name]={'size':path.stat().st_size,'sha256':digest(path)}
    return result

def build_delta(old,new,base,target,out):
    validate_install(old,base);validate_install(new,target)
    a,b=inventory(old),inventory(new)
    changed=[name for name,info in b.items() if a.get(name)!=info]
    manifest=dict(schema=1,base=base,target=target,files=b,changed=changed)
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        z.writestr(f'{APP_NAME}/{MANIFEST}',json.dumps(manifest,separators=(',',':')))
        for name in changed:z.write(safe_path(new,name),f'{APP_NAME}/{name}')
    return len(changed),len(b)

def reconstruct(archive,old,staging,base,target):
    validate_install(old,base)
    new=extract_portable(archive,staging)
    manifest=new/MANIFEST
    if not manifest.is_file() or manifest.stat().st_size>8*1024**2:raise ValueError('Invalid delta manifest')
    data=json.loads(manifest.read_text(encoding='utf-8'));manifest.unlink()
    if data.get('schema')!=1 or data.get('base')!=base or data.get('target')!=target:raise ValueError('Wrong delta version')
    files=data['files'];changed=data['changed']
    if not isinstance(files,dict) or not isinstance(changed,list) or len(files)>20000 or len(set(changed))!=len(changed) or not set(changed)<=set(files):raise ValueError('Invalid delta manifest')
    if len({n.casefold() for n in files})!=len(files) or any(n.casefold()==MANIFEST.casefold() for n in files):raise ValueError('Duplicate delta path')
    if (new/'diagnostics').exists() or any(n.split('/')[0].casefold()=='diagnostics' for n in files):raise ValueError('Delta must not contain local diagnostics')
    changed=set(changed)
    # Preflight every path and byte count before touching any reusable local
    # payload. Check downloaded files once, using the actual staged inventory.
    total=0;plan=[];nodes={}
    for name,info in files.items():
        dst=safe_path(new,name)
        register_tree_path(nodes,name.split('/'),False)
        if not isinstance(info,dict) or type(info.get('size')) is not int or info['size']<0 or not isinstance(info.get('sha256'),str) or not re.fullmatch(r'[0-9a-f]{64}',info['sha256']):
            raise ValueError('Invalid delta file metadata')
        total+=info['size']
        if total>MAX_UNPACKED:raise ValueError('Delta exceeds size limit')
        if name not in changed:
            src=safe_path(old,name)
            if not src.is_file() or src.stat().st_size!=info['size']:raise ValueError('Local file differs; full update required')
            plan.append((src,dst,info))
    downloaded=inventory(new)
    if set(downloaded)!=changed:raise ValueError('Unexpected delta contents')
    if any(downloaded[name]!=files[name] for name in changed):raise ValueError('Delta file verification failed')
    for src,dst,info in plan:
        if digest(src)!=info['sha256']:raise ValueError('Local file differs; full update required')
        dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
        if not dst.is_file() or dst.stat().st_size!=info['size'] or digest(dst)!=info['sha256']:raise ValueError('Delta file verification failed')
    from version import MARKER
    if 'diagnostics' in json.loads((new/MARKER).read_text(encoding='utf-8'))['entries']:(new/'diagnostics').mkdir()
    validate_install(new,target)
    return new

def verified_archive(old_archive,new_archive,base,target,out,channel='stable'):
    """Expose only a reconstructed, smaller patch; never overwrite a prior file."""
    if channel not in ('stable','experimental'):raise ValueError('Unsupported channel')
    out=Path(out)
    if out.exists() or out.is_symlink():raise FileExistsError(out)
    # The temporary output shares the final filesystem so promotion is atomic.
    # Failures clean both the extracted trees and the incomplete archive.
    with tempfile.TemporaryDirectory() as d,tempfile.TemporaryDirectory(prefix='.delta-',dir=out.parent) as candidate_dir:
        work=Path(d).resolve()
        candidate=Path(candidate_dir)/out.name
        old=extract_portable(old_archive,work/'old');new=extract_portable(new_archive,work/'new')
        if channel=='experimental':
            from updater import validate_channel_target
            validate_channel_target(old,base,channel);validate_channel_target(new,target,channel)
        changed,total=build_delta(old,new,base,target,candidate)
        rebuilt=reconstruct(candidate,old,work/'check',base,target)
        if channel=='experimental':validate_channel_target(rebuilt,target,channel)
        if inventory(rebuilt)!=inventory(new):raise RuntimeError('Delta reconstruction mismatch')
        full_size=Path(new_archive).stat().st_size;patch_size=candidate.stat().st_size
        if patch_size>=full_size:
            print('Full package is smaller; no delta emitted.')
            return None
        # Do not overwrite an existing artifact even if it appeared while
        # verifying. All publisher calls use a private output directory.
        if out.exists() or out.is_symlink():raise FileExistsError(out)
        os.replace(candidate,out)
        print(f'Delta verified: {changed}/{total} files changed; {patch_size:,} bytes vs {full_size:,} full.')
        return dict(changed=changed,total=total,patch_bytes=patch_size,full_bytes=full_size)


def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('old',type=Path);p.add_argument('new',type=Path);p.add_argument('base');p.add_argument('target');p.add_argument('out',type=Path);p.add_argument('--channel',choices=('stable','experimental'),default='stable');a=p.parse_args()
    verified_archive(a.old,a.new,a.base,a.target,a.out,a.channel)
if __name__=='__main__':main()
