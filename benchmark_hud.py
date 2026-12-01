"""Compare cached liquid generation with uncached rendering, CPU only."""
import argparse,json,time
from statistics import median
from pathlib import Path
from ornate_globe import render_globe,liquid_layer,_render

def placement_benchmark(count=2000):
    """Compare exact cached and uncached placement on the same runner."""
    from hud import Hud,hud_position
    geo=(0,0,1920,1080)
    desktop=dict(left=0,top=0,width=1920,height=1080)
    cases=[
        ('free_corner',dict(left=0,top=900,width=400,height=180),()),
        ('blocked_corners',dict(left=0,top=0,width=1920,height=180),
         (dict(left=0,top=900,width=150,height=180),dict(left=1770,top=900,width=150,height=180))),
        ('no_space',dict(left=0,top=0,width=1920,height=1080),()),
    ]
    results=[]
    for name,chat,extra in cases:
        h=Hud.__new__(Hud);h.layout=dict(width=120,height=120)
        h.preferred=None;h.protected_regions=extra;h.standalone_globe=True
        expected=hud_position(geo,chat,desktop,None,(120,120),extra,additional=True)
        assert h.cached_position(geo,chat,desktop)==expected
        for cached in (False,True):
            samples=[]
            for _ in range(5):
                start=time.perf_counter()
                for _ in range(count):
                    if cached:h.cached_position(geo,chat,desktop)
                    else:hud_position(geo,chat,desktop,None,(120,120),extra,additional=True)
                samples.append((time.perf_counter()-start)*1000000/count)
            results.append(dict(case=name,cached=cached,median_us=round(median(samples),3),iterations=count))
    return results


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
    return dict(scope='CPU render only, fixed and changing liquid fill; excludes Win32 presentation',results=results,changing_fill=changing,placement=placement_benchmark())

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);a=p.parse_args()
    result=json.dumps(run(),indent=2);print(result)
    if a.output:a.output.write_text(result+'\n',encoding='utf-8')
