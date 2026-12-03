"""Non-gating synthetic benchmark of full-palette membership, not capture FPS."""
import json,time,statistics
import numpy as np
from chat_style import palette_union,pixel_masks,_reference_masks,CUSTOM_COLOURS,DEFAULT_COLOURS

def reference(rgb,colours,tolerance):
    return np.logical_or.reduce(list(_reference_masks(rgb,colours,tolerance).values()))

def measure(fn,rgb,colours,tolerance,iterations=40):
    samples=[]
    for _ in range(5):
        start=time.perf_counter()
        for _ in range(iterations):fn(rgb,colours,tolerance)
        samples.append((time.perf_counter()-start)*1000/iterations)
    return statistics.median(samples)

def main():
    rng=np.random.default_rng(6336)
    results=[];ownership=[]
    for name,colours in (('custom',CUSTOM_COLOURS),('default',DEFAULT_COLOURS)):
        targets=np.array([[int(c[i:i+2],16) for i in (1,3,5)] for c in colours.values()],np.int16)
        rgb=targets[rng.integers(0,len(targets),(180,345))]
        rgb=np.clip(rgb+rng.integers(-35,36,rgb.shape),0,255).astype(np.uint8)
        for tolerance in (22,30):
            np.testing.assert_array_equal(reference(rgb,colours,tolerance),palette_union(rgb,colours,tolerance))
            before=measure(reference,rgb,colours,tolerance)
            after=measure(palette_union,rgb,colours,tolerance)
            results.append(dict(palette=name,tolerance=tolerance,reference_ms=round(before,4),union_ms=round(after,4),reduction_pct=round(100*(1-after/before),2)))
            expected=_reference_masks(rgb,colours,tolerance);actual=pixel_masks(rgb,colours,tolerance)
            assert list(actual)==list(expected)
            for key in expected:np.testing.assert_array_equal(actual[key],expected[key])
            before=measure(_reference_masks,rgb,colours,tolerance)
            after=measure(pixel_masks,rgb,colours,tolerance)
            ownership.append(dict(palette=name,tolerance=tolerance,reference_ms=round(before,4),ownership_ms=round(after,4),reduction_pct=round(100*(1-after/before),2)))
    print(json.dumps(dict(scope='Synthetic 180x345 mask operations; five medians of 40 calls; no capture or gameplay timings.',results=results,ownership=ownership),indent=2))

if __name__=='__main__':main()
