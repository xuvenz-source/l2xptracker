"""Pre-label evidence quality report. Geometry is not a target-state label."""
import argparse,json,hashlib
from collections import Counter
import numpy as np
from glyph_core import ink_bounds
from target_evidence import read_evidence,read_bundle_evidence
from target_tracking import name_crop,stamp
from target_pairs_06357 import name_layout as layout_8px
from target_name_geometry import layout_from_masks


def audit(samples):
    """Classify crop geometry only; never infer names or target absence."""
    counts=Counter();sizes=Counter();heights=Counter();seen=set();details=[]
    previous=None;gaps=0;nonmonotonic=0
    for meta,frame in samples:
        crop=name_crop(frame,meta['name'])
        identity=(crop.shape,hashlib.sha256(crop.tobytes()).digest())
        repeated=identity in seen;seen.add(identity)
        sizes[f"{crop.shape[1]}x{crop.shape[0]}"]+=1
        # Use the same luminance conversion and exact thresholds as OCR.
        from PIL import Image
        gray=np.asarray(Image.fromarray(crop).convert('L'))
        masks=(gray>=160,gray>=190)
        bounds=ink_bounds(masks[0])
        height=None if bounds is None else bounds[1]-bounds[0]
        if height is not None:heights[str(height)]+=1
        if any(not m.any() for m in masks):reason='empty_threshold'
        elif any(m.all() for m in masks):reason='solid_threshold'
        elif any(m[0].any() or m[-1].any() or m[:,0].any() or m[:,-1].any() for m in masks):
            reason='edge_ink'
        elif height==8:
            layout,profile_reason=layout_8px(masks,'geometry_verified')
            reason='native_8px_geometry_candidate' if layout is not None else 'native_8px_'+profile_reason
        elif height==10:
            layout,profile_reason=layout_from_masks(masks,'geometry_verified')
            reason='native_10px_geometry_candidate' if layout is not None else 'native_10px_'+profile_reason
        elif height not in (9,12):reason='unsupported_ink_height'
        elif not (masks[1][:,bounds[2]].any() and masks[1][:,bounds[3]-1].any()):
            reason='strong_boundary_mismatch'
        else:reason='native_geometry_candidate'
        counts[reason]+=1
        captured=stamp(meta['captured']);gap=None
        if previous is not None:
            gap=(captured-previous).total_seconds()
            if gap<=0:nonmonotonic+=1
            elif gap>2.5:gaps+=1
        previous=captured
        details.append(dict(id=meta['id'],geometry=reason,ink_height=height,
                            repeated_name_pixels=repeated,seconds_since_retained_sample=gap))
    return dict(samples=len(samples),unique_name_crops=len(seen),geometry=dict(counts),
                crop_sizes=dict(sizes),ink_heights=dict(heights),
                retained_gaps_over_2_5_seconds=gaps,nonmonotonic_timestamps=nonmonotonic,
                note='Retained samples are sparse and may be evicted. 8px narrow-gap and 10px strict layouts are reported separately from legacy 9/12px geometry. Geometry and gaps are not target labels or continuous capture statistics.',
                details=details)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('evidence')
    p.add_argument('--bundle',action='store_true')
    a=p.parse_args()
    samples=(read_bundle_evidence if a.bundle else read_evidence)(a.evidence)
    print(json.dumps(audit(samples),indent=2))


if __name__=='__main__':main()
