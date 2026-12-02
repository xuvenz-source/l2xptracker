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


def forecast_benchmark(count=500):
    """Compare dynamic forecast parity and same-run CPU time."""
    from collections import Counter
    from monster_library import empty,profile,forecasts,OverviewForecastCache
    lib=empty()
    for i in range(8):
        drop=dict(monster=f'Monster {i}',rows=[
            dict(name=f'Item {j}',group='25',chance='8',group_id=1+j//4)
            for j in range(12)],selected=list(range(12)),rate='')
        p=profile(drop,20,100,5)
        lib['profiles'][p['id']]=p
        lib['active'].append(p['id'])
    counts=Counter({k:i+1 for i,k in enumerate(lib['active'])})
    cache=OverviewForecastCache()
    times=[30+i*.1 for i in range(count)]
    expected=[forecasts(lib,counts,t) for t in times]
    assert [cache.get(lib,counts,t) for t in times]==expected
    results=[]
    for cached in (False,True):
        samples=[]
        for _ in range(3):
            start=time.perf_counter()
            for t in times:
                if cached:cache.get(lib,counts,t)
                else:forecasts(lib,counts,t)
            samples.append((time.perf_counter()-start)*1000/count)
        results.append(dict(cached=cached,median_ms=round(median(samples),4),iterations=count,profiles=8,selected_per_profile=12))
    return results


def previous_sparse_liquid(kind,d,steps):
    """Previous shader (0.63.32 pre-optimization), for same-run comparison."""
    import numpy as np
    from PIL import Image
    from ornate_globe import art_layers
    x,y,r,base,alpha,cavity,gloss=art_layers(d)
    rgb=base.astype(np.float32)
    if steps is None:
        rgb[cavity]=rgb[cavity]*.77+np.array((13,13,15))
    elif steps>0:
        surface=.784-1.568*steps/100
        if steps<100:
            wave=.045*np.sin((x[0]+.15)*3.8)*min(1,steps/10,(100-steps)/10)
            liquid=cavity & (y>=surface+wave)
        else:liquid=cavity
        lx,ly,lr=x[liquid],y[liquid],r[liquid]
        depth=np.clip((ly+.784)/1.568,0,1)
        hotspot=np.exp(-(((lx+.28)/.40)**2+((ly-surface-.13)/.35)**2))
        if kind=='hp':top=np.array((173,24,31));bottom=np.array((65,8,16));highlight=np.array((95,66,51))
        else:top=np.array((25,88,179));bottom=np.array((5,19,68));highlight=np.array((81,146,120))
        colour=top+(bottom-top)*depth[...,None]**1.4+hotspot[...,None]*highlight
        colour*=np.clip(1.04-.18*(lr/.784)**2,.75,1.04)[...,None]
        rgb[liquid]=colour
        if steps<100:
            edge=liquid & (y<surface+wave+.012)
            rgb[edge]=rgb[edge]*.82+np.array((30,25,23))
    reflected=gloss>0
    colour=rgb[reflected]
    rgb[reflected]=colour+(255-colour)*gloss[reflected,None]
    np.clip(rgb,0,255,out=rgb)
    return Image.fromarray(np.dstack((rgb.astype(np.uint8),alpha)),'RGBA')


def shader_benchmark(count=6):
    """Real cached art, uncached shading, alternating order, exact pixels."""
    from ornate_globe import art_layers
    results=[]
    for d in (80,120,240):
        art_layers(d)
        for steps in (None,1,50,89,100):
            args=('hp',d,steps)
            fns=(previous_sparse_liquid,liquid_layer.__wrapped__)
            assert fns[0](*args).tobytes()==fns[1](*args).tobytes()
            samples=[[],[]]
            for i in range(count):
                for j in ((0,1) if i%2==0 else (1,0)):
                    start=time.perf_counter();fns[j](*args)
                    samples[j].append((time.perf_counter()-start)*1000)
            results.append(dict(diameter=d,steps=steps,baseline_ms=round(median(samples[0]),3),
                                optimized_ms=round(median(samples[1]),3),identical=True))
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
    return dict(scope='CPU render only, fixed and changing liquid fill; excludes Win32 presentation',results=results,changing_fill=changing,placement=placement_benchmark(),overview_forecasts=forecast_benchmark(),shader=shader_benchmark())

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);a=p.parse_args()
    result=json.dumps(run(),indent=2);print(result)
    if a.output:a.output.write_text(result+'\n',encoding='utf-8')
