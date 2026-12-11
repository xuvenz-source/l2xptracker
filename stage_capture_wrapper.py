"""Build-only MIT wrapper adaptation: disable image export, retain native WGC.

The exact pinned wheel is audited before staging. No game code is modified.
The original native extension is copied byte-for-byte. OpenCV is not needed
for the two upstream image-save methods, which are deliberately disabled.
"""
import ast
from pathlib import Path
from zipfile import ZipFile
from audit_window_capture_wheel import inspect_wheel, DIST, SHA256

EXPECTED_METHODS = {'Frame', 'DxgiDuplicationFrame'}


def without_image_export(source):
    tree=ast.parse(source)
    imports=[node for node in tree.body if isinstance(node,ast.Import)
             and len(node.names)==1 and node.names[0].name=='cv2'
             and node.names[0].asname is None]
    if len(imports)!=1:raise ValueError('Unexpected upstream OpenCV import')
    calls=[]
    for node in tree.body:
        if not isinstance(node,ast.ClassDef):continue
        for method in node.body:
            if not isinstance(method,ast.FunctionDef) or method.name!='save_as_image':continue
            for stmt in method.body:
                if (isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Call)
                        and isinstance(stmt.value.func,ast.Attribute)
                        and isinstance(stmt.value.func.value,ast.Name)
                        and stmt.value.func.value.id=='cv2' and stmt.value.func.attr=='imwrite'):
                    calls.append((node.name,stmt))
    if len(calls)!=2 or {name for name,_ in calls}!=EXPECTED_METHODS:
        raise ValueError('Unexpected upstream image export contract')
    references=[n for n in ast.walk(tree) if isinstance(n,ast.Name) and n.id=='cv2']
    if len(references)!=2:raise ValueError('Unexpected OpenCV use')
    lines=source.splitlines(keepends=True)
    edits=[(imports[0].lineno-1,imports[0].end_lineno,[])]
    for _,stmt in calls:
        indent=' '*stmt.col_offset
        edits.append((stmt.lineno-1,stmt.end_lineno,
                      [indent+'raise RuntimeError("Image export disabled in L2 capture research")\n']))
    for start,end,replacement in sorted(edits,reverse=True):
        lines[start:end]=replacement
    result=''.join(lines)
    parsed=ast.parse(result)
    if any((isinstance(n,ast.Name) and n.id=='cv2') or
           (isinstance(n,ast.alias) and n.name.split('.')[0]=='cv2') for n in ast.walk(parsed)):
        raise ValueError('OpenCV reference remains')
    return '# Adapted from Windows Capture 2.0.1 (MIT); image export disabled. See bundled LICENCE.\n'+result


def stage_capture(wheel, folder):
    report=inspect_wheel(wheel)
    package=Path(folder)/'windows_capture'
    package.mkdir(parents=True,exist_ok=False)
    with ZipFile(wheel) as z:
        source=z.read('windows_capture/__init__.py').decode('utf-8')
        (package/'__init__.py').write_text(without_image_export(source),encoding='utf-8')
        native=report['native_members'][0]
        (package/Path(native).name).write_bytes(z.read(native))
        notice=DIST+'licenses/LICENCE'
        if notice not in report['notices']:raise ValueError('Original MIT notice missing')
        (package/'LICENCE').write_bytes(z.read(notice))
    return package


def verify_no_opencv(folder):
    """Fail on known OpenCV/FFmpeg payload names, not an exhaustive binary audit."""
    for path in Path(folder).rglob('*'):
        name=path.name.casefold()
        if name=='cv2' or name.startswith(('cv2.','opencv','ffmpeg','avcodec','avformat','avutil','swscale','swresample')):
            raise RuntimeError('Unexpected OpenCV/FFmpeg payload: '+path.name)
