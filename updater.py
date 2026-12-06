"""Release-only updates; no game or session information is transmitted."""
import hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, uuid, zipfile, time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from version import VERSION, BUILD_CHANNEL, CHANNEL_MIN_STABLE, APP_NAME, EXE_NAME, HELPER_NAME, MARKER, zip_name
from preferences import mark_failed_update, load_backup_retention, load_update_channel, UPDATE_CHANNELS

REPO='xuvenz-source/l2xptracker'
API=f'https://api.github.com/repos/{REPO}/releases/latest'
HOSTS={'api.github.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com'}
MAX_ZIP=300*1024**2
MAX_UNPACKED=1024**3

def version_key(value):
    if not isinstance(value,str) or not re.fullmatch(r'v?\d{1,5}\.\d{1,5}(?:\.\d{1,5})?',value):
        raise ValueError('Unsupported version')
    parts=tuple(int(x) for x in value.lstrip('v').split('.'))
    return parts+(0,) if len(parts)==2 else parts

def safe_url(url):
    p=urlsplit(url)
    if p.scheme!='https' or p.hostname not in HOSTS or p.username or p.password or p.port not in (None,443):
        raise ValueError('Unexpected update host')
    return url

class Redirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        safe_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def open_url(url):
    req=Request(safe_url(url),headers={'User-Agent':f'L2LegacyTracker/{VERSION}'})
    response=build_opener(Redirect()).open(req,timeout=25)
    try:safe_url(response.geturl())
    except Exception:response.close();raise
    return response

def small(url,limit):
    with open_url(url) as response:data=response.read(limit+1)
    if len(data)>limit:raise ValueError('Update metadata too large')
    return data

def release_info(data,current=VERSION,channel='stable',installed_channel='stable'):
    if channel not in UPDATE_CHANNELS or installed_channel not in UPDATE_CHANNELS:raise ValueError('Invalid update channel')
    if data.get('draft') or bool(data.get('prerelease'))!=(channel=='experimental'):return None
    tag=data.get('tag_name','')
    suffix='-experimental' if channel=='experimental' else ''
    if not re.fullmatch(r'v\d{1,5}\.\d{1,5}(?:\.\d{1,5})?'+suffix,tag):raise ValueError('Unexpected release tag')
    version=tag[1:len(tag)-len(suffix)] if suffix else tag[1:]
    switching=channel!=installed_channel
    if not switching and version_key(version)<=version_key(current):return None
    if switching and channel=='stable' and version_key(version)<version_key(CHANNEL_MIN_STABLE):return None
    if switching and channel=='experimental' and version_key(version)<=version_key(current):return None
    name=zip_name(version)
    def asset(filename):
        matches=[a for a in data.get('assets',[]) if a.get('name')==filename]
        url=f'https://github.com/{REPO}/releases/download/{tag}/{filename}'
        if len(matches)!=1 or matches[0].get('browser_download_url')!=url:
            raise ValueError('Release missing expected portable ZIP or checksum')
        return url
    info=dict(version=version,name=name,url=asset(name),checksum=asset(name+'.sha256'),notes=str(data.get('body') or '')[:1200],channel=channel,switching=switching)
    sizes={a.get('name'):a.get('size') for a in data.get('assets',[])}
    if type(sizes.get(name)) is int and 0<sizes[name]<=MAX_ZIP:info['size']=sizes[name]
    # Exact installed-version to latest-version delta; no intermediate patches.
    # Unsupported bases still use the verified full package.
    if switching:return info
    from delta import delta_name
    patch=delta_name(current,version)
    try:
        url=asset(patch);checksum=asset(patch+'.sha256')
        sizes={a.get('name'):a.get('size') for a in data.get('assets',[])}
        if type(sizes.get(patch)) is int and type(sizes.get(name)) is int and 0<sizes[patch]<sizes[name]<=MAX_ZIP:
            info['delta']=dict(name=patch,url=url,checksum=checksum,size=sizes[patch])
    except ValueError:pass
    return info

def check_release(channel=None):
    channel=load_update_channel() if channel is None else channel
    if channel not in UPDATE_CHANNELS:raise ValueError('Invalid update channel')
    try:
        if channel=='stable':return release_info(json.loads(small(API,2*1024**2)),channel=channel,installed_channel=BUILD_CHANNEL)
        # Dedicated prerelease feed; do not accidentally offer stable or
        # arbitrary prereleases. Pick by numeric version, not publication time.
        releases=json.loads(small(f'https://api.github.com/repos/{REPO}/releases?per_page=100',8*1024**2))
        candidates=[]
        for data in releases:
            tag=data.get('tag_name','')
            if data.get('draft') or not data.get('prerelease') or not re.fullmatch(r'v\d{1,5}\.\d{1,5}(?:\.\d{1,5})?-experimental',tag):continue
            candidates.append((version_key(tag.removesuffix('-experimental')),data))
        if not candidates:return None
        return release_info(max(candidates,key=lambda item:item[0])[1],channel=channel,installed_channel=BUILD_CHANNEL)
    except HTTPError as e:
        if e.code==404:return None
        raise

def read_smoke_report(path):
    if not path.is_file() or not ordinary_tree(path) or path.stat().st_size>65536:
        raise ValueError('Invalid update self-test report')
    data=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or data.get('ok') is not True:
        raise ValueError('Update self-test did not succeed')
    return data


def validate_channel_target(root,version,channel):
    # New channel-aware builds record their identity in the frozen self-test.
    data=read_smoke_report(root/'Build self-test.json')
    if data.get('app_version')!=version or data.get('channel')!=channel:
        raise ValueError('Update package channel or version does not match')

def validate_transition(version,channel):
    if channel not in UPDATE_CHANNELS:raise ValueError('Invalid update channel')
    if channel!=BUILD_CHANNEL:
        if load_update_channel()!=channel:raise ValueError('Update channel selection changed')
        if channel=='stable':
            if version_key(version)<version_key(CHANNEL_MIN_STABLE):raise ValueError('Stable build does not support switching channels')
            return
    if version_key(version)<=version_key(VERSION):raise ValueError('Update is not newer')

def expected_hash(data,name):
    m=re.fullmatch(r'([0-9a-fA-F]{64})[ \t]+\*?'+re.escape(name),data.decode('ascii').strip())
    if not m:raise ValueError('Invalid release checksum')
    return m[1].lower()

def download(url,dest,digest,progress=None,expected_size=None):
    total=0;h=hashlib.sha256();last=0
    with open_url(url) as response,dest.open('xb') as out:
        try:length=int(response.headers.get('Content-Length','0'))
        except (ValueError,TypeError,AttributeError):length=0
        size=expected_size if type(expected_size) is int and 0<expected_size<=MAX_ZIP else length if 0<length<=MAX_ZIP else None
        if progress:progress(0,size)
        while chunk:=response.read(256*1024):
            total+=len(chunk)
            if total>MAX_ZIP:raise ValueError('Update archive too large')
            # The release size or response length, when known, is an
            # exact upper bound. Stop before writing excess payload bytes.
            if size is not None and total>size:raise ValueError('Update download exceeds expected size')
            h.update(chunk);out.write(chunk)
            now=time.monotonic()
            if progress and now-last>=.1:progress(total,size);last=now
        if size is not None and total!=size:raise ValueError('Incomplete update download')
    if h.hexdigest()!=digest:raise ValueError('Checksum mismatch; nothing installed')
    if progress:progress(total,size)

def valid_part(p):
    reserved={'CON','PRN','AUX','NUL',*(f'COM{x}' for x in '123456789¹²³'),*(f'LPT{x}' for x in '123456789¹²³')}
    return bool(p and p not in ('.','..') and not re.search(r'[<>:"\\|?*\x00-\x1f]',p)
                and not p.endswith((' ','.')) and p.split('.')[0].upper() not in reserved)

def register_tree_path(nodes,parts,directory):
    """Reject Windows case aliases and file/parent collisions."""
    for i in range(1,len(parts)+1):
        name='/'.join(parts[:i]);key=name.casefold()
        entry=(name,i<len(parts) or directory)
        if nodes.setdefault(key,entry)!=entry:raise ValueError('Conflicting archive path hierarchy')


def portable_entries(entries):
    """Validate the complete Windows path tree before writing any member."""
    seen=set();nodes={};total=0;plan=[]
    if len(entries)>20000:raise ValueError('Too many archive entries')
    for e in entries:
        raw=e.orig_filename
        if raw!=e.filename:raise ValueError('Unsafe normalized archive path')
        parts=raw.rstrip('/').split('/')
        if parts[0]!=APP_NAME or not all(valid_part(p) for p in parts) or (len(parts)==1 and not e.is_dir()):
            raise ValueError('Unsafe archive path')
        mode=(e.external_attr>>16)&0xffff
        if stat.S_IFMT(mode) not in (0,stat.S_IFREG,stat.S_IFDIR) or e.external_attr&0x400:
            raise ValueError('Unsupported archive file type')
        if (e.is_dir() and (e.file_size or stat.S_IFMT(mode)==stat.S_IFREG)) or (not e.is_dir() and stat.S_IFMT(mode)==stat.S_IFDIR):
            raise ValueError('Archive entry type mismatch')
        key='/'.join(parts).casefold()
        if key in seen:raise ValueError('Duplicate archive path')
        seen.add(key);total+=e.file_size
        if total>MAX_UNPACKED:raise ValueError('Unpacked update too large')
        # Implicit parent directories count too. Case aliases and file/
        # directory collisions must be rejected on every host, not just NTFS.
        register_tree_path(nodes,parts,e.is_dir())
        plan.append((e,parts))
    return plan


def extract_portable(archive,directory):
    directory=Path(directory)
    root=directory/APP_NAME
    # All callers use a fresh payload tree. Never write into pre-existing
    # children, including a directory junction or dangling symlink.
    if root.exists() or root.is_symlink():raise ValueError('Update payload destination already exists')
    # Windows may expand an ordinary 8.3 temporary path when resolving
    # it. Inspect existing components rather than compare spellings.
    for parent in (directory,*directory.absolute().parents):
        try:st=parent.lstat()
        except FileNotFoundError:continue
        if not stat.S_ISDIR(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400:
            raise ValueError('Unsafe extraction destination')
    with zipfile.ZipFile(archive) as z:
        plan=portable_entries(z.infolist())
        for e,parts in plan:
            dest=directory.joinpath(*parts)
            if e.is_dir():dest.mkdir(parents=True,exist_ok=True);continue
            dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(e) as src,dest.open('xb') as out:shutil.copyfileobj(src,out,256*1024)
    return root

def install_manifest(root,version):
    return dict(schema=1,version=version,entries=sorted(p.name for p in root.iterdir() if p.name!=MARKER))

def updater_payload(root):
    """Prefer the packaged internal helper; accept legacy installations."""
    embedded=root/'_internal'/'updater'/HELPER_NAME
    legacy=root/HELPER_NAME
    for candidate in (embedded,legacy):
        if candidate.exists() or candidate.is_symlink():
            if not candidate.is_file() or not ordinary_tree(candidate) or any(
                    p.is_symlink() or getattr(p,'is_junction',lambda:False)()
                    for p in candidate.parents if p!=root and p.is_relative_to(root)):
                raise ValueError('Invalid update helper')
            return candidate
    raise ValueError('Incomplete installation: update helper missing')

def validate_install(root,version):
    if root.is_symlink() or root.resolve()!=root or not root.is_dir():
        raise ValueError('Use a normal local installation folder')
    marker=root/MARKER
    if not marker.is_file() or not ordinary_tree(marker) or marker.stat().st_size>65536:
        raise ValueError('Invalid installation marker')
    if json.loads(marker.read_text(encoding='utf-8'))!=install_manifest(root,version):
        raise ValueError('Installation folder changed; extract a fresh ZIP to a dedicated folder')
    diagnostics=root/'diagnostics'
    if diagnostics.exists() or diagnostics.is_symlink():
        if not diagnostics.is_dir() or not ordinary_tree(diagnostics):raise ValueError('Diagnostics must be a normal local directory')
    legacy=root/HELPER_NAME
    if (legacy.exists() or legacy.is_symlink()) and (not legacy.is_file() or not ordinary_tree(legacy)):
        raise ValueError('Invalid legacy update helper')
    for name in (EXE_NAME,'_internal','ocr'):
        p=root/name
        if not p.exists() or p.is_symlink() or getattr(p.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('Incomplete or linked installation payload')
    if not (root/EXE_NAME).is_file() or not (root/'_internal').is_dir() or not (root/'ocr').is_dir():
        raise ValueError('Incomplete installation')
    updater_payload(root)

def clean_env():
    env=os.environ.copy()
    for k in list(env):
        if k.startswith('_PYI_') or k in ('PYTHONHOME','PYTHONPATH','TESSDATA_PREFIX'):env.pop(k,None)
    env['PYINSTALLER_RESET_ENVIRONMENT']='1'
    if os.name=='nt':
        windows=Path(os.environ.get('WINDIR',r'C:\Windows'))
        env['PATH']=str(windows/'System32')+';'+str(windows)
    return env

def smoke_test(root,report,*,version=None,channel=None,require_identity=False):
    # The report must originate from this invocation, not a stale file.
    if report.exists() or report.is_symlink():raise ValueError('Update self-test report already exists')
    proc=subprocess.run([str(root/EXE_NAME),'--self-test',str(report)],cwd=root,env=clean_env(),timeout=100)
    try:
        if proc.returncode:raise ValueError('Self-test process exited unsuccessfully')
        data=read_smoke_report(report)
        # Older stable builds may lack identity fields. Never ignore a
        # declared mismatch, and require both for experimental/switching.
        for key,expected in (('app_version',version),('channel',channel)):
            if expected is not None and (require_identity or key in data) and data.get(key)!=expected:
                raise ValueError('Running update self-test identity does not match')
    except (OSError,ValueError,TypeError) as exc:
        raise RuntimeError('New application failed its self-test; current version unchanged') from exc

STAGE_OWNER='.l2tracker-stage-owner.json'

def stage_owner(root,staging,state):
    return dict(schema=1,installation=str(root.resolve()),folder=staging.name,state=state)

def register_stage(root,staging):
    with (staging/STAGE_OWNER).open('x',encoding='utf-8') as out:
        json.dump(stage_owner(root,staging,'active'),out)

def abandon_stage(root,staging):
    """Only mark a stage this updater owns; callers must verify live install."""
    try:
        if staging.parent!=root.parent or not staging.name.startswith('.l2tracker-update-') or not ordinary_tree(staging):return
        marker=staging/STAGE_OWNER
        if not marker.is_file() or marker.stat().st_size>4096:return
        if json.loads(marker.read_text(encoding='utf-8'))!=stage_owner(root,staging,'active'):return
        temp=staging/(STAGE_OWNER+'.tmp')
        with temp.open('x',encoding='utf-8') as out:json.dump(stage_owner(root,staging,'abandoned'),out)
        os.replace(temp,marker)
    except (OSError,ValueError,TypeError):pass

def prune_abandoned_stages(root,active_version,protect=None):
    """Never remove unmarked legacy folders, active stages or other installs."""
    removed=[];warnings=[]
    try:
        validate_install(root,active_version)
        for path in root.parent.iterdir():
            if path==protect or not re.fullmatch(r'\.l2tracker-update-[a-z0-9_]{8}',path.name):continue
            try:
                if not path.is_dir() or not ordinary_tree(path):continue
                marker=path/STAGE_OWNER
                if not marker.is_file() or marker.stat().st_size>4096:continue
                if json.loads(marker.read_text(encoding='utf-8'))!=stage_owner(root,path,'abandoned'):continue
                shutil.rmtree(path);removed.append(path)
            except (OSError,ValueError,TypeError) as exc:warnings.append(f'{path.name}: {exc}')
    except (OSError,ValueError,TypeError) as exc:warnings.append(str(exc))
    return removed,warnings

def stage_update(info,root,progress=lambda text:None,byte_progress=None):
    def fetch(asset,archive,digest):
        if byte_progress is None:download(asset['url'],archive,digest)
        else:download(asset['url'],archive,digest,progress=byte_progress,expected_size=asset.get('size'))
    progress('Checking installation and preparing update…')
    validate_install(root,VERSION)
    channel=info.get('channel',BUILD_CHANNEL)
    validate_transition(info['version'],channel)
    if 'channel' in info and load_update_channel()!=channel:raise ValueError('Update channel selection changed')
    staging=Path(tempfile.mkdtemp(prefix='.l2tracker-update-',dir=root.parent)).resolve()
    try:
        register_stage(root,staging)
        patch=info.get('delta') if channel==BUILD_CHANNEL else None
        if patch:
            try:
                from delta import reconstruct
                if channel=='experimental':validate_channel_target(root,VERSION,channel)
                progress(f"Downloading direct update v{VERSION} → v{info['version']} ({patch['size']/1024**2:.1f} MiB)…")
                digest=expected_hash(small(patch['checksum'],4096),patch['name'])
                archive=staging/patch['name'];fetch(patch,archive,digest)
                progress('Verifying and reconstructing incremental update…')
                new=reconstruct(archive,root,staging,VERSION,info['version'])
                if channel=='experimental':validate_channel_target(new,info['version'],channel)
                progress('Testing the updated application…')
                smoke_test(new,staging/'smoke.json',version=info['version'],channel=channel,require_identity=channel=='experimental');archive.unlink();return staging
            except Exception as exc:
                progress(f'Incremental patch unavailable: {exc}. Using full package.')
                shutil.rmtree(staging)
                staging.mkdir()
                register_stage(root,staging)
        progress('Downloading full update package…')
        digest=expected_hash(small(info['checksum'],4096),info['name'])
        archive=staging/info['name'];fetch(info,archive,digest)
        progress('Extracting and verifying update files…')
        new=extract_portable(archive,staging)
        validate_install(new,info['version'])
        if channel!=BUILD_CHANNEL or channel=='experimental':validate_channel_target(new,info['version'],channel)
        progress('Testing the updated application…');smoke_test(new,staging/'smoke.json',version=info['version'],channel=channel,require_identity=channel!=BUILD_CHANNEL or channel=='experimental')
        archive.unlink();return staging
    except Exception:
        abandon_stage(root,staging)
        shutil.rmtree(staging,ignore_errors=True);raise

def launch_helper(root,staging,version,channel=BUILD_CHANNEL):
    work=Path(tempfile.mkdtemp(prefix='L2TrackerUpdater-')).resolve()
    helper=work/HELPER_NAME
    try:
        shutil.copy2(updater_payload(root),helper)
        return subprocess.Popen([str(helper),'--apply',str(os.getpid()),str(root),str(staging),version,channel],
                                cwd=work,env=clean_env(),close_fds=True)
    except Exception:
        shutil.rmtree(work,ignore_errors=True)
        raise

def wait_for_exit(pid,timeout=60):
    import ctypes
    from ctypes import wintypes
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
    k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];k.WaitForSingleObject.restype=wintypes.DWORD
    k.CloseHandle.argtypes=[wintypes.HANDLE];k.CloseHandle.restype=wintypes.BOOL
    h=k.OpenProcess(0x00100000,False,pid)
    if not h:
        if ctypes.get_last_error()==87:return
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if k.WaitForSingleObject(h,int(timeout*1000))!=0:raise RuntimeError('Tracker did not exit; update cancelled')
    finally:k.CloseHandle(h)

def launch_app(root):
    proc=subprocess.Popen([str(root/EXE_NAME),'--after-update'],cwd=root,env=clean_env(),close_fds=True)
    try:code=proc.wait(timeout=4)
    except subprocess.TimeoutExpired:return
    raise RuntimeError(f'Updated application exited during startup ({code})')

def update_failure_detail(exc):
    """Distinguish possible Windows file locks from unrelated failures."""
    if isinstance(exc,OSError) and getattr(exc,'winerror',None) in (5,32,33):
        return ('Windows denied access to an update file or folder. Close File Explorer '
                'windows showing the tracker or diagnostics folder, close open diagnostic '
                'files and terminals, and check that the installation folder is writable. '
                'Then retry the update.\nDetails: '+str(exc))
    return str(exc)


class FolderRenameLocked(RuntimeError):
    """A directory rename exhausted bounded Windows sharing retries."""


class InstallationFolderLocked(FolderRenameLocked):
    """The first installation rename failed; the previous install is intact."""


def rename_install(source,destination,timeout=15):
    """Retry transient Windows sharing/access errors, never force a rename.

    Explorer, scanners and exiting child processes can hold directory
    handles briefly. A persistent lock must leave the old install intact.
    """
    deadline=time.monotonic()+timeout
    while True:
        try:
            os.replace(source,destination)
            return
        except OSError as exc:
            if getattr(exc,'winerror',None) not in (5,32,33):raise
            if not source.is_dir() or destination.exists() or destination.is_symlink():raise
            remaining=deadline-time.monotonic()
            if remaining<=0:
                raise FolderRenameLocked(
                    'Windows could not rename the installation folder. Close other tracker instances, '
                    'File Explorer windows or terminals open in the tracker or diagnostics folder, '
                    'and any program using its files. Retry the update. '
                    f'Folder: {source}. Original error: {exc}') from exc
            time.sleep(min(.5,remaining))


def switch_install(root,staging,new_version,launch=launch_app,channel=BUILD_CHANNEL):
    if staging.parent!=root.parent or not staging.name.startswith('.l2tracker-update-'):
        raise ValueError('Invalid staging location')
    new=staging/APP_NAME
    validate_install(root,VERSION);validate_install(new,new_version)
    validate_transition(new_version,channel)
    if channel!=BUILD_CHANNEL or channel=='experimental':validate_channel_target(new,new_version,channel)
    # Rename first. If Windows blocks this step, neither installation nor
    # staged diagnostics has been modified; the verified package is retryable.
    backup=root.with_name(root.name+'.backup-'+VERSION+'-'+uuid.uuid4().hex[:8])
    try:rename_install(root,backup)
    except FolderRenameLocked as exc:
        raise InstallationFolderLocked(
            'Windows is preventing the tracker folder from being renamed. '
            'Close File Explorer windows showing the tracker or its diagnostics folder, '
            'close files opened from diagnostics, and close terminals in that folder. '
            'Do not reopen the tracker while retrying. Your previous installation is unchanged. '
            'Choose Retry installation to use the verified download again.\n'
            f'Installation: {root}\nDetails: {exc}') from exc
    moved=False
    try:
        # Copy from the renamed original inside the rollback transaction.
        # This preserves any evidence written while the user resolved a lock.
        diagnostics=backup/'diagnostics'
        if diagnostics.is_dir() and any(diagnostics.iterdir()):
            target=new/'diagnostics'
            if target.is_dir():
                if any(target.iterdir()):raise ValueError('Staged diagnostics directory must be empty')
                shutil.copytree(diagnostics,target,dirs_exist_ok=True)
            else:
                target=root.with_name(root.name+'.diagnostics-'+uuid.uuid4().hex[:12])
                shutil.copytree(diagnostics,target)
        rename_install(new,root);moved=True;launch(root)
    except Exception as exc:
        try:
            if moved:rename_install(root,root.with_name(root.name+'.failed-'+uuid.uuid4().hex[:8]))
            rename_install(backup,root)
        except Exception as rollback:
            raise RuntimeError(f'Update failed. Restore backup manually: {backup}. Rollback error: {rollback}') from rollback
        raise RuntimeError(f'Update failed; previous installation restored: {update_failure_detail(exc)}') from exc
    return backup

def ordinary_tree(path):
    """Do not follow symlinks, junctions or other reparse points."""
    def ordinary(p):
        st=p.lstat()
        return not (stat.S_ISLNK(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400) and (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode))
    if not ordinary(path):return False
    # A regular file is already a complete tree. Windows os.walk(file)
    # raises NotADirectoryError when its error callback is enabled.
    if path.is_file():return True
    for folder,dirs,files in os.walk(path,followlinks=False,onerror=lambda e:(_ for _ in ()).throw(e)):
        for name in dirs+files:
            if not ordinary(Path(folder)/name):return False
    return True

def prune_backups(root,keep=None,active_version=VERSION,protect=None):
    """Only prune recognised sibling installations, after checking the active one.
    Cleanup is best-effort and never changes an update's success/rollback result.
    """
    keep=load_backup_retention() if keep is None else keep
    if type(keep) is not int or keep not in (0,1,2):raise ValueError('Invalid backup retention')
    removed=[];warnings=[]
    if not keep:return removed,warnings
    root=Path(root)
    # Do not manage other installations when launched from a recovery copy.
    if re.search(r'\.(?:backup|failed)-',root.name):return removed,warnings
    pattern=re.compile(re.escape(root.name)+r'\.backup-(\d{1,5}\.\d{1,5}(?:\.\d{1,5})?)-[0-9a-f]{8}')
    try:
        validate_install(root,active_version)
        candidates=[]
        for path in root.parent.iterdir():
            match=pattern.fullmatch(path.name)
            if not match:continue
            try:
                version=match[1]
                if version_key(version)>=version_key(active_version):continue
                if not ordinary_tree(path):continue
                validate_install(path,version)
                candidates.append((version_key(version),path.stat().st_mtime_ns,path.name,path,version))
            except (OSError,ValueError,TypeError):continue
        candidates.sort(reverse=True)
        retained=set()
        if protect is not None:retained.add(Path(protect))
        for _,_,_,path,_ in candidates:
            if len(retained)>=keep:break
            retained.add(path)
        for _,_,_,path,version in candidates:
            if path in retained:continue
            try:
                if not ordinary_tree(path):continue
                validate_install(path,version)
                shutil.rmtree(path);removed.append(path)
            except (OSError,ValueError,TypeError) as e:warnings.append(f'{path.name}: {e}')
    except (OSError,ValueError,TypeError) as e:warnings.append(str(e))
    return removed,warnings

def helper_main():
    if len(sys.argv)==3 and sys.argv[1]=='--self-test':
        Path(sys.argv[2]).write_text('ok',encoding='utf-8');return 0
    if len(sys.argv) not in (6,7) or sys.argv[1]!='--apply' or os.name!='nt':return 1
    _,_,pid,old,staged,version,*extra=sys.argv
    channel=extra[0] if extra else BUILD_CHANNEL
    # A separate visible window survives the old application's exit.
    import tkinter as tk
    from updater_view import UpdateView
    import queue, threading
    root=tk.Tk();root.title('L2 Legacy Tracker — installing update')
    root.resizable(False,False)
    view=UpdateView(root,version)
    view.pack(fill='both',expand=True)
    view.stage('Waiting for the old tracker to close…')
    root.protocol('WM_DELETE_WINDOW',lambda:None)
    q=queue.Queue();result=[1]
    def work():
        try:
            wait_for_exit(int(pid))
            q.put(('stage','Installing verified files and retaining a backup…'))
            while True:
                try:
                    backup=switch_install(Path(old),Path(staged),version,channel=channel)
                    break
                except InstallationFolderLocked as exc:
                    decision=queue.Queue(maxsize=1)
                    q.put(('locked',(str(exc),decision)))
                    if decision.get()!='retry':
                        raise RuntimeError('Update cancelled. The previous installation is unchanged. Reopen the tracker normally to try again.') from exc
                    q.put(('stage','Retrying installation using the verified download…'))
            shutil.rmtree(staged,ignore_errors=True)
            q.put(('stage','Removing older installation backups and abandoned update files…'))
            # Never enter the rollback/error branch because of optional cleanup.
            try:removed,warnings=prune_backups(Path(old),active_version=version,protect=backup)
            except Exception as e:removed,warnings=[],[str(e)]
            try:stale,extra=prune_abandoned_stages(Path(old),version,protect=Path(staged));warnings.extend(extra)
            except Exception as e:stale=[];warnings.append(str(e))
            q.put(('done',(len(removed),len(stale),len(warnings))))
        except Exception as exc:
            # Only retire a failed stage if the original install survived or was restored.
            try:
                validate_install(Path(old),VERSION)
                abandon_stage(Path(old),Path(staged))
            except (OSError,ValueError,TypeError):pass
            try:mark_failed_update(version)
            except OSError:pass
            q.put(('error',update_failure_detail(exc)))
    def poll():
        try:
            while True:
                kind,value=q.get_nowait()
                if kind=='stage':view.stage(value)
                elif kind=='locked':
                    message,decision=value
                    view.error(message,title='Installation folder is in use')
                    def choose(action,decision=decision):
                        view.actions([])
                        root.protocol('WM_DELETE_WINDOW',lambda:None)
                        view.stage('Retrying installation…' if action=='retry' else 'Cancelling update…')
                        decision.put_nowait(action)
                    view.actions([('Retry installation',lambda:choose('retry')),('Cancel update',lambda:choose('cancel'))])
                    root.protocol('WM_DELETE_WINDOW',lambda:choose('cancel'))
                elif kind=='done':
                    count,stale,warnings=value;result[0]=0
                    view.complete('Update installed. Tracker launched.'+(f' Removed {count} old backup(s).' if count else '')+(f' Removed {stale} abandoned update folder(s).' if stale else '')+(' Some update files could not be cleaned.' if warnings else ''))
                    root.after(450,root.destroy);return
                else:
                    view.error(value+'\nSettings and session history were not modified.',title='Update not installed')
                    view.actions([('Close',root.destroy)])
                    root.protocol('WM_DELETE_WINDOW',root.destroy);return
        except queue.Empty:root.after(75,poll)
    threading.Thread(target=work,daemon=True).start()
    root.after(75,poll);root.mainloop();return result[0]

if __name__=='__main__':sys.exit(helper_main())
