"""Run on the existing Windows tracker PC; produce a tested portable ZIP."""
import argparse, json, os, shutil, struct, subprocess, sys, tempfile, zipfile
from importlib import metadata
from pathlib import Path
from version import VERSION, BUILD_CHANNEL, APP_NAME, HELPER_NAME, MARKER, zip_name
from updater import install_manifest, extract_portable, validate_install, updater_payload
from package_inventory import package_inventory
from run_capture_smoke import validate_result
from stage_capture_wrapper import stage_capture, verify_no_opencv
from release_capture_gate import validate_capture_package

ROOT = Path(__file__).resolve().parent
NAME = APP_NAME
ZIPNAME = zip_name()


def find_tesseract(override=None):
    possible = [override] if override else [shutil.which('tesseract.exe'), str(Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Tesseract-OCR' / 'tesseract.exe'), str(Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'Tesseract-OCR' / 'tesseract.exe')]
    for item in possible:
        if not item: continue
        exe = Path(item).expanduser().resolve()
        if exe.is_dir(): exe = exe / 'tesseract.exe'
        if exe.is_file() and (exe.parent/'tessdata'/'eng.traineddata').is_file(): return exe
    raise RuntimeError('Cannot find Tesseract with English language data. Run Build Portable.bat with your Tesseract installation folder as an argument, or reinstall English OCR data.')


def copy_ocr(exe, dest):
    # Preserve the installed runtime, its adjacent DLLs and language data,
    # including available notices/licenses; exclude uninstallers and shortcuts.
    dest.mkdir()
    for source in exe.parent.iterdir():
        name=source.name.lower()
        if source.is_file() and (name=='tesseract.exe' or name.endswith('.dll') or name.startswith(('license','licence','copying','notice','copyright','readme','authors'))):
            shutil.copy2(source,dest/source.name)
        elif source.is_dir() and name in ('tessdata','licenses','licences','doc','docs','share'):
            shutil.copytree(source,dest/source.name)
    assert (dest/'tesseract.exe').is_file()
    assert (dest/'tessdata'/'eng.traineddata').is_file()


def copy_python_notices(dest):
    dest.mkdir()
    # Preserve installed license and notice files for bundled dependencies.
    for dist in metadata.distributions():
        name = dist.metadata.get('Name') or 'unknown'
        for entry in dist.files or []:
            if not any(part.lower().startswith(('license','licence','copying','notice','copyright')) for part in entry.parts): continue
            source = Path(dist.locate_file(entry))
            if not source.is_file(): continue
            rel = Path(*entry.parts)
            if rel.is_absolute() or '..' in rel.parts: continue
            target = dest / name / rel
            target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(source,target)
    for name in ('LICENSE.txt','LICENSE','README.txt'):
        source = Path(sys.base_prefix)/name
        if source.is_file(): shutil.copy2(source, dest/('Python-'+name))


def validate_smoke_report(result,returncode,version,channel):
    """Do not package a successful-looking report from another binary."""
    if returncode or not isinstance(result,dict) or result.get('ok') is not True:
        raise RuntimeError('Frozen app failed self-test: '+str(result))
    if result.get('app_version')!=version or result.get('channel')!=channel:
        raise RuntimeError('Frozen app version/channel does not match the source candidate')
    if channel=='experimental' and result.get('reviewed_indexes') is not True:
        raise RuntimeError('Frozen reviewed glyph index self-test did not complete')
    if channel=='experimental' and result.get('composition_indexes') is not True:
        raise RuntimeError('Frozen native composition self-test did not complete')


def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--tesseract'); parser.add_argument('--embedded-only',action='store_true',help=argparse.SUPPRESS); parser.add_argument('--native-capture-research',action='store_true',help='Experimental-only native capture research candidate'); parser.add_argument('--native-capture-wheel',type=Path); args=parser.parse_args()
    if args.native_capture_research:
        if BUILD_CHANNEL!='experimental':
            raise RuntimeError('Native research is restricted to Experimental builds')
        if args.native_capture_wheel is None or metadata.version('numpy')!='2.5.5':
            raise RuntimeError('Native research requires the pinned capture wheel and NumPy')
    elif args.native_capture_wheel is not None:
        raise RuntimeError('Native capture wheel requires explicit research build')
    if os.name!='nt' or struct.calcsize('P')!=8 or os.environ.get('PROCESSOR_ARCHITECTURE','').upper() not in ('AMD64','X86_64'):
        raise RuntimeError('Run this builder on 64-bit x86 Windows using 64-bit Python.')
    ocr=find_tesseract(args.tesseract)
    print('Using OCR:',ocr,flush=True)
    with tempfile.TemporaryDirectory(prefix='L2PortableBuild-') as tmp:
        # Windows runners may supply an 8.3 short path (RUNNER~1). Resolve
        # before creating or validating the portable installation directories.
        work=Path(tmp).resolve(strict=True)
        cmd=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed','--noupx','--name',NAME,'--distpath',str(work/'dist'),'--workpath',str(work/'build'),'--specpath',str(work),'--paths',str(ROOT),'--hidden-import','mss.windows','--copy-metadata','pytesseract','--icon',str(ROOT/'tracker.ico'),str(ROOT/'tracker.py')]
        if args.native_capture_research:
            package=stage_capture(args.native_capture_wheel,work/'capture-stage')
            cmd[-1:-1]=['--paths',str(package.parent),'--hidden-import','smoke_window_capture',
                       '--hidden-import','windows_capture','--exclude-module','cv2']
        else:
            cmd[-1:-1]=['--exclude-module','windows_capture']
        subprocess.run(cmd,cwd=ROOT,check=True)
        app=work/'dist'/NAME
        helper_cmd=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--noupx','--name',Path(HELPER_NAME).stem,'--distpath',str(work/'helper-dist'),'--workpath',str(work/'helper-build'),'--specpath',str(work),'--paths',str(ROOT),str(ROOT/'updater.py')]
        subprocess.run(helper_cmd,cwd=ROOT,check=True)
        embedded=app/'_internal'/'updater'/HELPER_NAME
        embedded.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(work/'helper-dist'/HELPER_NAME,embedded)
        copy_ocr(ocr,app/'ocr')
        copy_python_notices(app/'Third-party notices')
        shutil.copy2(ROOT/'READ ME - Portable.txt',app/'READ ME.txt')
        shutil.copy2(ROOT/'THIRD PARTY.txt',app/'THIRD PARTY.txt')
        if args.native_capture_research:
            # Require actual installed notice files rather than only metadata.
            notices=app/'Third-party notices'
            for name in ('numpy',):
                matches=[p for p in notices.iterdir() if p.name.lower().replace('_','-')==name]
                if len(matches)!=1 or not any(p.is_file() for p in matches[0].rglob('*')):
                    raise RuntimeError('Missing native dependency notices: '+name)
            with (app/'READ ME.txt').open('a',encoding='utf-8') as stream:
                stream.write('\nEXPERIMENTAL BACKGROUND CAPTURE\nDesktop chat capture remains the default. Stop tracking and bind chat. In Settings > Advanced, use the background capture research panel to test chat or all calibrated areas for 20 seconds. Switch to the game, then cover it without minimising. The trial does not track rewards. To try live native chat, enable Use experimental background chat capture before starting a new session; the option lasts only for this application run. Turn off Pause when Lineage 2 loses focus for background tracking. Enable diagnostic collection before starting to try calibrated auxiliary HP/MP and level/XP readings and target/character diagnostics. Target and character candidates do not establish kills or change session identity. Native chat interruptions may miss rewards; there is no automatic desktop chat fallback. Stop before rebinding and restore a minimised client. Review totals and export diagnostics after testing.\n')
            capture_notices=notices/'windows-capture'
            capture_notices.mkdir(exist_ok=False)
            shutil.copy2(package/'LICENCE',capture_notices/'LICENCE')
            verify_no_opencv(app)
            with (app/'THIRD PARTY.txt').open('a',encoding='utf-8') as stream:
                stream.write('\nExperimental native capture research: Windows Capture 2.0.1 (MIT), adapted Python wrapper with image export disabled; original native extension unchanged. NumPy 2.5.5. OpenCV not bundled. See bundled notices and https://github.com/NiiightmareXD/windows-capture. Research candidate; redistribution review remains required.\n')
        report=work/'smoke.json'
        # Avoid relying on PATH or Python environment settings from this PC.
        env=os.environ.copy(); env['PATH']=str(Path(os.environ['WINDIR'])/'System32')+';'+os.environ['WINDIR']
        for key in ('PYTHONHOME','PYTHONPATH','TESSDATA_PREFIX'): env.pop(key,None)
        exe=app/(NAME+'.exe')
        p=subprocess.run([str(exe),'--self-test',str(report)],cwd=work,env=env,timeout=90)
        if not report.is_file(): raise RuntimeError('Frozen app did not write its self-test report. No ZIP created.')
        result=json.loads(report.read_text(encoding='utf-8'))
        validate_smoke_report(result,p.returncode,VERSION,BUILD_CHANNEL)
        if args.native_capture_research:
            native_report=work/'native-smoke.json'
            p=subprocess.run([str(exe),'--native-capture-self-test',str(native_report)],
                             cwd=work,env=env,timeout=60)
            raw=native_report.read_bytes() if native_report.is_file() else b''
            native=validate_result(raw,p.returncode)
            if not native['passed']:
                raise RuntimeError('Full portable native capture self-test failed: '+native['status'])
            (app/'Native capture self-test.json').write_text(json.dumps(native,indent=2),encoding='utf-8')
        helper_report=work/'helper-smoke.txt'
        # Run an extracted copy outside the installation, just like a live update.
        helper_test=work/'helper-test'
        helper_test.mkdir()
        helper=helper_test/HELPER_NAME
        shutil.copy2(updater_payload(app),helper)
        p=subprocess.run([str(helper),'--self-test',str(helper_report)],cwd=helper_test,env=env,timeout=90)
        if p.returncode or not helper_report.is_file() or helper_report.read_text(encoding='utf-8')!='ok':raise RuntimeError('Update helper self-test failed')
        print('Frozen tracker and updater self-tests passed.',flush=True)
        shutil.copy2(report,app/'Build self-test.json')
        (app/'diagnostics').mkdir(exist_ok=True)
        # Package only the internal updater. The running application extracts
        # a temporary helper outside the installation before replacing it.
        (app/MARKER).write_text(json.dumps(install_manifest(app,VERSION),indent=2),encoding='utf-8')
        validate_install(app,VERSION)
        if (app/HELPER_NAME).exists():raise RuntimeError('Unexpected duplicate top-level updater')
        output=ROOT/'Share with friends'; output.mkdir(exist_ok=True)
        final=output/ZIPNAME; partial=output/(ZIPNAME+'.tmp')
        try:
            with zipfile.ZipFile(partial,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for f in sorted(app.rglob('*')):
                    if f==app/'diagnostics':z.write(f,Path(NAME)/'diagnostics')
                    elif f.is_file() and 'diagnostics' not in f.relative_to(app).parts:z.write(f,Path(NAME)/f.relative_to(app))
            with zipfile.ZipFile(partial) as z:
                if z.testzip() is not None: raise RuntimeError('ZIP integrity check failed')
            # Exercise the actual release archive with the same extraction and
            # installation validation code used by the in-app updater.
            print('Validating release archive with the updater...',flush=True)
            staged=extract_portable(partial,work/'archive-check')
            validate_install(staged,VERSION)
            print('Release archive extraction and installation validation passed.',flush=True)
            if args.native_capture_research:
                validate_capture_package(partial, VERSION, required=True)
            inventory=package_inventory(partial)
            inventory['archive_bytes']=partial.stat().st_size
            print('Portable package inventory (bytes):\n'+json.dumps(inventory,indent=2),flush=True)
            os.replace(partial,final)
        finally: partial.unlink(missing_ok=True)
        print('\nBUILD SUCCESS. Share this entire ZIP:\n'+str(final),flush=True)

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('\nBUILD FAILED:',exc,file=sys.stderr); sys.exit(1)
