"""Compare cached liquid generation with uncached rendering, CPU only."""
import argparse,json,time
from statistics import median
from pathlib import Path
from ornate_globe import render_globe,liquid_layer,_render

def placement_key_benchmark(count=10000):
    """Compare previous and current exact rectangle keys, not native calls."""
    from hud import rect_key
    def previous(rect):
        return tuple(rect[k] for k in ('left','top','width','height')) if rect else None
    rects=(dict(left=-1920,top=0,width=3840,height=1080),
           dict(left=20,top=640,width=400,height=180),
           *(dict(left=100*i,top=12,width=120,height=120) for i in range(6)))
    def old():
        return tuple(previous(r) for r in rects)
    def new():
        return tuple(map(rect_key,rects))
    assert old()==new()
    samples=[[],[]]
    fns=(old,new)
    for i in range(6):
        for j in ((0,1) if i%2==0 else (1,0)):
            start=time.perf_counter()
            for _ in range(count):fns[j]()
            samples[j].append((time.perf_counter()-start)*1000000/count)
    before,after=map(median,samples)
    return dict(previous_us=round(before,3),candidate_us=round(after,3),
                iterations=count,rectangles=len(rects),identical=True,
                reduction_pct=round(100*(1-after/before),2))


def dashboard_rate_benchmark(count=5000):
    """Compare the two dashboard views' gross formatting, excluding Tk writes."""
    from decimal import Decimal
    from history import rate
    from prestige_dashboard import GrossRateFrame
    results=[]
    for kind,seconds in (('float',3456.25),('decimal',Decimal('3456.25'))):
        totals=(1234567,98765,345678)
        def old():
            return (tuple(rate(n,seconds) for n in totals),tuple(rate(n,seconds) for n in totals))
        def new():
            frame=GrossRateFrame(seconds,*totals)
            return frame.get(),frame.get()
        assert old()==new()
        fns=(old,new);samples=[[],[]]
        for i in range(6):
            for j in ((0,1) if i%2==0 else (1,0)):
                start=time.perf_counter()
                for _ in range(count):fns[j]()
                samples[j].append((time.perf_counter()-start)*1000000/count)
        before,after=map(median,samples)
        results.append(dict(kind=kind,previous_us=round(before,3),candidate_us=round(after,3),
                            iterations=count,identical=True,reduction_pct=round(100*(1-after/before),2)))
    return results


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


def previous_scanline_liquid(kind,d,steps):
    """0.63.36 shader, uncached, for direct same-run comparison."""
    import numpy as np
    from PIL import Image
    from ornate_globe import art_layers
    # Cached supersampled background, independent of numerical text.
    x,y,r,base,alpha,cavity,gloss=art_layers(d)
    if steps==0:
        # Empty glass needs only the small reflection patch. Keep the rest
        # of the already byte-valued background out of floating-point work.
        rgb=base.copy()
        reflected=gloss>0
        colour=base[reflected].astype(np.float32)
        rgb[reflected]=np.clip(colour+(255-colour)*gloss[reflected,None],0,255).astype(np.uint8)
        return Image.fromarray(np.dstack((rgb,alpha)),'RGBA')
    # Keep unchanged metal/glass pixels in the original uint8 image.
    # The previous float32 assignment was a precision boundary; preserve
    # it before edge and reflection calculations, then quantize only once.
    rgb=base.copy()
    if steps is None:
        liquid=cavity
        colour=(base[liquid].astype(np.float32)*.77+np.array((13,13,15))).astype(np.float32)
    elif steps>0:
        # Fill height is proportional to the measured fraction, not guessed
        # from text. At full and empty the wave never leaves a false gap.
        surface=.784-1.568*steps/100
        # The horizontal wave is identical on every row. Broadcast one
        # scanline rather than evaluating sine across the supersampled grid.
        if steps<100:
            wave=.045*np.sin((x[0]+.15)*3.8)*min(1,steps/10,(100-steps)/10)
            liquid=cavity & (y>=surface+wave)
        else:
            # A full globe has no surface edge or wave.
            liquid=cavity
        # Shade only the pixels that will actually be copied into the
        # liquid. Keep the original arithmetic order and precision, but
        # avoid allocating full-image RGB float arrays for empty glass.
        lx,ly,lr=x[liquid],y[liquid],r[liquid]
        depth=np.clip((ly+.784)/1.568,0,1)
        hotspot=np.exp(-(((lx+.28)/.40)**2+((ly-surface-.13)/.35)**2))
        if kind=='hp':top=np.array((173,24,31));bottom=np.array((65,8,16));highlight=np.array((95,66,51))
        else:top=np.array((25,88,179));bottom=np.array((5,19,68));highlight=np.array((81,146,120))
        colour=top+(bottom-top)*depth[...,None]**1.4+hotspot[...,None]*highlight
        colour*=np.clip(1.04-.18*(lr/.784)**2,.75,1.04)[...,None]
        colour=colour.astype(np.float32)
        if steps<100:
            edge=(liquid & (y<surface+wave+.012))[liquid]
            colour[edge]=colour[edge]*.82+np.array((30,25,23))
    else:
        raise ValueError('Invalid fill steps')
    # Reflection overlaps some liquid pixels. Blend there before converting
    # to bytes, then blend the remaining reflection over the original base.
    weights=gloss[liquid]
    selected=weights>0
    patch=colour[selected]
    colour[selected]=patch+(255-patch)*weights[selected,None]
    np.clip(colour,0,255,out=colour)
    rgb[liquid]=colour.astype(np.uint8)
    reflected=(gloss>0)&~liquid
    patch=base[reflected].astype(np.float32)
    rgb[reflected]=np.clip(patch+(255-patch)*gloss[reflected,None],0,255).astype(np.uint8)
    return Image.fromarray(np.dstack((rgb,alpha)),'RGBA')

def scanline_benchmark(count=8):
    """Compare the actual previous shader with the new scanline shader."""
    from ornate_globe import art_layers
    results=[]
    for d in (80,120,240):
        art_layers(d)
        for kind in ('hp','mp'):
            for steps in (31,89,100):
                args=(kind,d,steps)
                fns=(previous_scanline_liquid,liquid_layer.__wrapped__)
                assert fns[0](*args).tobytes()==fns[1](*args).tobytes()
                samples=[[],[]]
                for i in range(count):
                    for j in ((0,1) if i%2==0 else (1,0)):
                        start=time.perf_counter();fns[j](*args)
                        samples[j].append((time.perf_counter()-start)*1000)
                before,after=map(median,samples)
                results.append(dict(diameter=d,kind=kind,steps=steps,
                                    previous_ms=round(before,3),scanline_ms=round(after,3),
                                    reduction_pct=round(100*(1-after/before),2),identical=True))
    return results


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


def vital_fill_benchmark(count=1000):
    """Exact same-run comparison of full-bar fill caching and direct decode."""
    import numpy as np
    from vital_monitor import VitalMonitor
    from vitals import bar_fraction
    results=[]
    for width in (100,246,400):
        for kind,colour in (('hp',(180,20,20)),('mp',(20,20,180))):
            frames=[]
            for fill in (0,width//4,width//2,width):
                bar=np.zeros((10,width,3),np.uint8)
                bar[:,:fill]=colour
                frames.append(bar)
            for workload,sequence in (
                ('static',[frames[2]]*count),
                ('mostly_static',[frames[(i//25)%4] for i in range(count)]),
                ('changing',[frames[i%4] for i in range(count)]),
            ):
                monitor=VitalMonitor()
                expected=[bar_fraction(bar,kind) for bar in sequence]
                assert [monitor.fraction_for(kind,bar) for bar in sequence]==expected
                samples=[[],[]]
                for i in range(5):
                    for j in ((0,1) if i%2==0 else (1,0)):
                        monitor=VitalMonitor()
                        decode=bar_fraction if j==0 else lambda bar,k:monitor.fraction_for(k,bar)
                        start=time.perf_counter()
                        actual=[decode(bar,kind) for bar in sequence]
                        samples[j].append((time.perf_counter()-start)*1e6/count)
                        assert actual==expected
                baseline,cached=map(median,samples)
                results.append(dict(width=width,kind=kind,workload=workload,frames=count,
                                    direct_us=round(baseline,3),cached_us=round(cached,3),
                                    reduction_pct=round(100*(1-cached/baseline),2),identical=True))
    return results


def previous_boolean_liquid(kind,d,steps):
    # Exact pre-0.63.54 boolean-mask implementation.
    import numpy as np
    from PIL import Image
    from ornate_globe import art_layers,glass_reflection,liquid_scanlines,liquid_wave_scanline
    x,y,r,base,alpha,cavity,gloss=art_layers(d)
    # Allocate the final RGBA array once. The RGB view replaces the old
    # full-size RGB copy followed by a second RGB+alpha stack allocation.
    rgba=np.empty((*base.shape[:2],4),dtype=np.uint8)
    rgb=rgba[:,:,:3];rgb[:]=base;rgba[:,:,3]=alpha
    rows,cols,patch=glass_reflection(d)
    rgb[rows,cols]=patch
    if steps==0:
        return Image.fromarray(rgba,'RGBA')
    # Keep unchanged metal/glass pixels in the original uint8 image.
    # The previous float32 assignment was a precision boundary; preserve
    # it before edge and reflection calculations, then quantize only once.
    if steps is None:
        liquid=cavity
        colour=(base[liquid].astype(np.float32)*.77+np.array((13,13,15))).astype(np.float32)
    elif steps>0:
        # Fill height is proportional to the measured fraction, not guessed
        # from text. At full and empty the wave never leaves a false gap.
        surface=.784-1.568*steps/100
        # The horizontal wave is identical on every row. Broadcast one
        # scanline rather than evaluating sine across the supersampled grid.
        if steps<100:
            wave=liquid_wave_scanline(d)*min(1,steps/10,(100-steps)/10)
            liquid=cavity & (y>=surface+wave)
        else:
            # A full globe has no surface edge or wave.
            liquid=cavity
        # Shade only the pixels that will actually be copied into the
        # liquid. Keep the original arithmetic order and precision, but
        # avoid allocating full-image RGB float arrays for empty glass.
        # The horizontal hotspot term and vertical depth/hotspot terms
        # depend on just one coordinate. Evaluate their original float32
        # arithmetic on scanlines, then gather only the filled pixels.
        # Keep exp of the summed terms (not a product of exponentials).
        # This preserves the rounding order of the previous shader.
        horizontal,hp_gradient,mp_gradient=liquid_scanlines(d)
        vertical=((y[:,0]-surface-.13)/.35)**2
        hotspot=np.exp(-(np.broadcast_to(horizontal[None,:],liquid.shape)[liquid]
                         +np.broadcast_to(vertical[:,None],liquid.shape)[liquid]))
        lr=r[liquid]
        if kind=='hp':gradient=hp_gradient;highlight=np.array((95,66,51))
        else:gradient=mp_gradient;highlight=np.array((81,146,120))
        # Gather only the liquid pixels from the cached exact gradient;
        # the per-fill hotspot and original precision remain unchanged.
        colour=np.broadcast_to(gradient[:,None,:],(*liquid.shape,3))[liquid]
        colour+=hotspot[...,None]*highlight
        colour*=np.clip(1.04-.18*(lr/.784)**2,.75,1.04)[...,None]
        colour=colour.astype(np.float32)
        if steps<100:
            edge=(y<surface+wave+.012)[liquid]
            colour[edge]=colour[edge]*.82+np.array((30,25,23))
    else:
        raise ValueError('Invalid fill steps')
    # Reflection overlaps some liquid pixels. Blend there before converting
    # to bytes, then blend the remaining reflection over the original base.
    weights=gloss[liquid]
    selected=weights>0
    patch=colour[selected]
    colour[selected]=patch+(255-patch)*weights[selected,None]
    np.clip(colour,0,255,out=colour)
    rgb[liquid]=colour.astype(np.uint8)
    # The static reflection is already present outside the liquid. The
    # shaded liquid assignment above overwrites the overlapping pixels.
    return Image.fromarray(rgba,'RGBA')


def partial_fill_index_benchmark(count=8):
    """Same-run exact previous boolean vs indexed partial-fill shading."""
    from ornate_globe import art_layers,INDEXED_FILL_MAX
    results=[]
    for d in (80,120,240):
        art_layers(d)
        for kind in ('hp','mp'):
            for steps in (1,17,31,32,50,51,89):
                args=(kind,d,steps)
                fns=(previous_boolean_liquid,liquid_layer.__wrapped__)
                assert fns[0](*args).tobytes()==fns[1](*args).tobytes()
                samples=[[],[]]
                for i in range(count):
                    for j in ((0,1) if i%2==0 else (1,0)):
                        start=time.perf_counter();fns[j](*args)
                        samples[j].append((time.perf_counter()-start)*1000)
                before,after=map(median,samples)
                results.append(dict(diameter=d,kind=kind,steps=steps,indexed=steps<=INDEXED_FILL_MAX,
                    previous_ms=round(before,3),candidate_ms=round(after,3),
                    reduction_pct=round(100*(1-after/before),2),identical=True))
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
    return dict(scope='CPU render only, fixed and changing liquid fill; excludes Win32 presentation',results=results,changing_fill=changing,placement=placement_benchmark(),placement_keys=placement_key_benchmark(),dashboard_rates=dashboard_rate_benchmark(),overview_forecasts=forecast_benchmark(),shader=shader_benchmark(),scanline_shader=scanline_benchmark(),partial_fill_index=partial_fill_index_benchmark(),vital_fill=vital_fill_benchmark())

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);a=p.parse_args()
    result=json.dumps(run(),indent=2);print(result)
    if a.output:a.output.write_text(result+'\n',encoding='utf-8')
