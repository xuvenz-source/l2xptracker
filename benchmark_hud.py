"""Compare cached liquid generation with uncached rendering, CPU only."""
import argparse,json,time
from statistics import median
from pathlib import Path
from ornate_globe import render_globe,liquid_layer,_render

def run(count=12):
    results=[]
    for d in (80,120,240):
        for reuse in (False,True):
            _render.cache_clear();liquid_layer.cache_clear()
            render_globe('hp',d,.89,'449/505 - 89%')
            _render.cache_clear();liquid_layer.cache_clear()
            times=[]
            for i in range(count):
                if not reuse:liquid_layer.cache_clear()
                start=time.perf_counter()
                render_globe('hp',d,.89,f'{449+i}/505 - 89%')
                times.append((time.perf_counter()-start)*1000)
            results.append(dict(diameter=d,reuse_liquid=reuse,median_ms=round(median(times),3),frames=count))
    changing=[]
    # Changing fill, unlike the fixed-fill workload above, exercises the
    # liquid shader on each miss. Warm static art and font resources first.
    for d in (80,120,240):
        for kind in ('hp','mp'):
            render_globe(kind,d,.5,'50%')
            _render.cache_clear();liquid_layer.cache_clear()
            times=[]
            for i in range(count):
                fraction=(1+int(i*98/max(1,count-1)))/100
                start=time.perf_counter()
                render_globe(kind,d,fraction,f'{round(fraction*100)}%')
                times.append((time.perf_counter()-start)*1000)
            changing.append(dict(diameter=d,kind=kind,median_ms=round(median(times),3),frames=count))
    return dict(scope='CPU render only, fixed and changing liquid fill; excludes Win32 presentation',results=results,changing_fill=changing)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);a=p.parse_args()
    result=json.dumps(run(),indent=2);print(result)
    if a.output:a.output.write_text(result+'\n',encoding='utf-8')
