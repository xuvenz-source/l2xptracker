"""Offline geometry audit of calibrated reward foregrounds.

Measure ink at candidate cuts and outside complete physical slots. This is
not an alignment selector: a cut-free lattice may still be wrong, and
foreground pixels alone do not identify rewards or prove clipping.
"""
import numpy as np
from chat_style import row_bounds
from chat_native import reward_mask_reader,green_mask_reader

PROFILES=(('xp',(235,245)),('adena',(180,195)),('item',(230,250)),('shot',(230,250)))

def foreground_profiles(rgb):
    if (not isinstance(rgb,np.ndarray) or rgb.dtype!=np.uint8 or rgb.ndim!=3
            or rgb.shape[2]!=3 or min(rgb.shape[:2])<1 or rgb.shape[0]*rgb.shape[1]>1000000):
        raise ValueError('Unsupported chat context geometry')
    result=[]
    for kind,thresholds in PROFILES:
        reader=green_mask_reader(rgb) if kind=='item' else reward_mask_reader(rgb,kind)
        for threshold in thresholds:
            mask=reader(threshold)
            counts=mask.sum(axis=1)
            crossing=(mask[:-1]&mask[1:]).sum(axis=1)
            result.append((kind,threshold,[(int(i),int(counts[i])) for i in np.flatnonzero(counts)],
                           [(int(i)+1,int(crossing[i])) for i in np.flatnonzero(crossing)]))
    return result

def boundary_report(height,width,profiles,pitch,phase):
    if (type(height) is not int or type(width) is not int or min(height,width)<1
            or height*width>1000000 or type(pitch) is not int or not 10<=pitch<=40
            or type(phase) is not int or not 0<=phase<pitch):
        raise ValueError('Unsupported lattice geometry')
    start,end=row_bounds(height,pitch,phase)
    cuts=[y for y in range(start+pitch,end,pitch) if 0<y<height]
    result=[]
    for kind,threshold,occupied,crossings in profiles:
        ink=dict(occupied);cross=dict(crossings)
        # Boundary at y lies between original rows y-1 and y.
        contacts=[dict(row=y,above=ink.get(y-1,0),below=ink.get(y,0),connected=cross.get(y,0))
                  for y in cuts if ink.get(y-1,0) or ink.get(y,0)]
        result.append(dict(profile=kind,threshold=threshold,contacts=contacts,
            connected_pixels=sum(c['connected'] for c in contacts),
            excluded_top_ink=sum(n for y,n in ink.items() if y<start),
            excluded_bottom_ink=sum(n for y,n in ink.items() if y>=end),
            last_complete_row_ink=ink.get(end-1,0) if end>start else 0))
    return dict(pitch=pitch,phase=phase,start=start,end=end,internal_cuts=cuts,profiles=result)

def compare_lattices(rgb,lattices):
    """Use the same source pixels for every explicitly supplied lattice."""
    profiles=foreground_profiles(rgb)
    return [boundary_report(*rgb.shape[:2],profiles,p,phase) for p,phase in lattices]

def audit_context_archive(path,alternates=()):
    """Compare the recorded latest context against explicitly selected lattices."""
    import hashlib,zipfile
    from pathlib import Path
    from replay_diagnostic_zip import MAX_ARCHIVE,validated_samples,read_png
    path=Path(path)
    if not 0<path.stat().st_size<=MAX_ARCHIVE:raise ValueError('Unsupported diagnostic archive size')
    alternates=tuple(alternates)
    if len(alternates)>32:raise ValueError('Too many alternate lattices')
    with path.open('rb') as source,zipfile.ZipFile(source) as archive:
        source.seek(0);digest=hashlib.file_digest(source,'sha256').hexdigest()
        manifest,_,_=validated_samples(archive)
        context=manifest.get('context')
        if not isinstance(context,dict):raise ValueError('No retained latest chat context')
        configured=context.get('configured_pitch')
        alignment=context.get('alignment')
        if (type(configured) is not int or not 10<=configured<=40
                or not isinstance(alignment,list) or len(alignment)!=3 or type(alignment[2]) is not bool):
            raise ValueError('Missing recorded lattice geometry')
        colours=manifest.get('colours')
        expected={'xp':'#FF00FF','adena':'#FFFF00','item':'#00FF00','consumable':'#00AAFF'}
        if not isinstance(colours,dict) or any(not isinstance(colours.get(k),str) or colours[k].upper()!=v for k,v in expected.items()):
            raise ValueError('Nonstandard reward palette; fixed-threshold context audit not applicable')
        rgb=read_png(archive,'latest-queued-chat.png','RGB',1000000)
    adopted=tuple(alignment[:2])
    lattices=tuple(dict.fromkeys((adopted,*[tuple(pair) for pair in alternates])))
    reports=compare_lattices(rgb,lattices)
    return dict(schema=1,sha256=digest,configured_pitch=configured,adopted=alignment,
                shape=list(rgb.shape[:2]),reports=reports,
                scope='Latest queued chat context only; not source provenance for earlier OCR rows. Fixed calibrated foreground thresholds, no inferred text, repair, alignment selection or reward authority.')

def main():
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive')
    parser.add_argument('--lattice',nargs=2,type=int,action='append',default=[],metavar=('PITCH','PHASE'))
    args=parser.parse_args()
    print(json.dumps(audit_context_archive(args.archive,args.lattice),indent=2))

if __name__=='__main__':main()
