"""Developer-only replay of retained vital masks; no capture or OCR.

Recorded digit claims are not independent ground truth. Dark masks are
evaluated as research evidence only, never used to authorize a reading.
"""
import argparse,json,re,zipfile
from collections import Counter
from pathlib import Path
import numpy as np
from vitals import (FILL_PROFILES,DARK_DIAGNOSTIC_PROFILES,_fill_from_mask,
                    paired_endpoint_fraction,compatible_pair)
from replay_diagnostic_zip import read_member,MAX_ARCHIVE,MAX_MEMBERS
from vital_digits import decode

MAX_REPORT=8*1024*1024
MAX_OBSERVATIONS=64

def shape_of(record,min_h,max_h,min_w,max_w):
    h,w=record.get('height'),record.get('width')
    if type(h) is not int or type(w) is not int or not min_h<=h<=max_h or not min_w<=w<=max_w:
        raise ValueError('Unsupported mask shape')
    return h,w

def unpack_profile(record,shape,*,occupancy=False):
    h,w=shape;n=h*w;size=(n+7)//8
    value=record.get('packed_hex')
    if not isinstance(value,str) or len(value)!=2*size or not re.fullmatch('[0-9a-fA-F]+',value):
        raise ValueError('Invalid packed mask')
    raw=bytes.fromhex(value)
    if n%8 and raw[-1]&((1<<(8-n%8))-1):raise ValueError('Nonzero mask padding')
    mask=np.unpackbits(np.frombuffer(raw,np.uint8),count=n).reshape(shape).astype(bool)
    if occupancy:
        for key,expected in (('row_counts',mask.sum(1)),('column_counts',mask.sum(0))):
            counts=record.get(key)
            if (not isinstance(counts,list) or len(counts)!=len(expected)
                    or any(type(v) is not int for v in counts) or counts!=expected.tolist()):
                raise ValueError('Mask occupancy mismatch')
    return mask

def fill_masks(record,kind):
    shape=shape_of(record,5,26,65,512)
    profiles=record.get('profiles')
    if not isinstance(profiles,list) or len(profiles)!=3:raise ValueError('Invalid fill profiles')
    def checked(entries,thresholds,labels=None):
        masks=[]
        for i,(entry,(minimum,a,b)) in enumerate(zip(entries,thresholds)):
            if (not isinstance(entry,dict) or entry.get('channel_min_exclusive')!=minimum
                    or entry.get('contrast_min_exclusive')!=[a,b]
                    or (labels is not None and entry.get('profile')!=labels[i])):
                raise ValueError('Unexpected fill profile')
            masks.append(unpack_profile(entry,shape,occupancy=True))
        return masks
    masks=checked(profiles,FILL_PROFILES[kind],('production','moderate','relaxed'))
    dark=record.get('dark_colour_comparison')
    if dark is not None:
        if not isinstance(dark,dict) or not isinstance(dark.get('profiles'),list) or len(dark['profiles'])!=2:
            raise ValueError('Invalid dark comparison')
        masks.extend(checked(dark['profiles'],DARK_DIAGNOSTIC_PROFILES[kind]))
    if any(np.any(a&~b) for a,b in zip(masks,masks[1:])):raise ValueError('Non-nested colour profiles')
    return masks

def valid_pair(value):
    if value is None:return None
    if (not isinstance(value,list) or len(value)!=2 or any(type(v) is not int for v in value)
            or not 0<=value[0]<=value[1]<=9999999 or value[1]==0):
        raise ValueError('Invalid native pair')
    return tuple(value)

def numeric_claim(record):
    if record is None:return None,None,'unavailable'
    if not isinstance(record,dict):raise ValueError('Invalid numeric observation')
    shape=shape_of(record,1,28,1,100)
    entries=record.get('thresholds')
    if not isinstance(entries,list) or len(entries)!=2:raise ValueError('Invalid digit thresholds')
    masks=[];pairs=[]
    for entry,threshold in zip(entries,(140,175)):
        if not isinstance(entry,dict) or entry.get('threshold')!=threshold:raise ValueError('Unexpected digit threshold')
        masks.append(unpack_profile(entry,shape))
        pairs.append(valid_pair(entry.get('decoded_pair')))
    if np.any(masks[1]&~masks[0]):raise ValueError('Non-nested digit thresholds')
    # Re-run the current exact threshold decoders without consulting fill.
    # Preserve the previous claims separately so a changed glyph library
    # cannot silently change the denominator of a historical comparison.
    decoded=[decode(mask,t) if 10<=shape[0]<=16 and shape[1]>=40 else None
             for mask,t in zip(masks,(140,175))]
    recorded=pairs[0] if pairs[0]==pairs[1] else None
    current=decoded[0] if decoded[0]==decoded[1] else None
    return recorded,current,'same' if pairs==decoded else 'changed'

def observations(report,*,recent):
    if not isinstance(report,dict):raise ValueError('Invalid vital report')
    sources=(('native_misses','native'),('missing_fill','missing'),('success_controls','control')) if recent else (
        ('history','native'),('missing_fill_history','missing'),('success_controls','control'))
    count=0
    for key,category in sources:
        # Full reports also have latest aliases. Do not count those twice.
        bars=report.get(key)
        if bars is None and not recent and category!='control':
            alias=report.get('bars' if category=='native' else 'missing_fill',{})
            if not isinstance(alias,dict):raise ValueError('Invalid latest observations')
            bars={kind:[row] for kind,row in alias.items()}
        if bars is None:continue
        if not isinstance(bars,dict) or any(k not in ('hp','mp') for k in bars):raise ValueError('Invalid vital cohort')
        for kind in ('hp','mp'):
            rows=bars.get(kind,[])
            if not isinstance(rows,list):raise ValueError('Invalid vital history')
            for row in rows:
                count+=1
                if count>MAX_OBSERVATIONS:raise ValueError('Too many vital observations')
                if not isinstance(row,dict):raise ValueError('Invalid vital observation')
                yield category,kind,row

def dark_geometry_comparison(masks,pair):
    """Offline comparison only: expose false-full background hypotheses.

    Use the unchanged production geometry on each darker research mask
    separately. This is not the live estimator or a recovery candidate.
    """
    result=[]
    for i,mask in enumerate(masks,1):
        fraction=_fill_from_mask(mask)
        status=('numeric_unavailable' if pair is None else 'abstained' if fraction is None else
                'compatible' if compatible_pair(pair,fraction) else 'incompatible')
        result.append(dict(profile=i,estimate=fraction,status=status,
                           near_full_incompatible=status=='incompatible' and fraction>=.99))
    return result


def endpoint_segment_audit(masks,pair):
    """Describe detached tails at existing endpoint quorums, without trimming.

    The first contiguous-by-gap segment is an observation, not a proposed
    live fill. Do not select a segment using the recorded numeric ratio.
    """
    result=[]
    for label,mask,quorum in zip(('production','moderate'),masks[:2],(1,2)):
        h,w=mask.shape
        active=np.flatnonzero(mask[:,:8].sum(1)>=4)
        if len(active)<max(5,(3*h+4)//5):
            result.append(dict(profile=label,status='weak_anchor',segments=[]));continue
        if active[-1]-active[0]+1!=len(active):
            result.append(dict(profile=label,status='split_anchor',segments=[]));continue
        xs=np.flatnonzero(mask[int(active[0]):int(active[-1])+1].sum(0)>=quorum)
        if not len(xs) or xs[0]>max(5,round(h*.5)):
            result.append(dict(profile=label,status='left_anchor_missing',segments=[]));continue
        cuts=np.flatnonzero(np.diff(xs)>h)+1
        groups=np.split(xs,cuts)
        segments=[dict(start=int(g[0]),stop=int(g[-1])+1,occupied=len(g)) for g in groups]
        end=segments[0]['stop']
        fraction=end/w
        residual=None if pair is None else fraction-pair[0]/pair[1]
        result.append(dict(profile=label,status='detached_tail' if len(segments)>1 else 'single_segment',
                           segments=segments,first_segment_residual=residual,
                           first_segment_compatible=compatible_pair(pair,fraction)))
    return result


def row_endpoint_audit(masks):
    """Research-only per-row extent histogram at fixed colour thresholds.

    No numeric ratio input, no choice of an endpoint and no discarded
    inconvenient rows. Preserve every anchored row including early stops.
    A gap wider than the full bar height terminates its first segment;
    expose the final ink extent separately to show detached colour.
    """
    result=[]
    for label,mask in zip(('production','moderate','relaxed'),masks[:3]):
        h,w=mask.shape
        rows=[];hist=Counter()
        for y in np.flatnonzero(mask[:,:8].sum(1)>=4):
            xs=np.flatnonzero(mask[y])
            gaps=np.flatnonzero(np.diff(xs)>h)
            first=int(xs[gaps[0]] if len(gaps) else xs[-1])+1
            last=int(xs[-1])+1
            rows.append(dict(row=int(y),first_segment_stop=first,last_stop=last,
                             detached=first!=last))
            hist[first]+=1
        # Sorted by column, not by closeness to a recorded digit claim.
        result.append(dict(profile=label,anchor_rows=len(rows),rows=rows,
                           first_segment_histogram=[dict(stop=x,rows=n) for x,n in sorted(hist.items())]))
    return result


def profile_geometry_audit(masks,pair):
    """Explain anchor/endpoint limits without changing any live estimate."""
    result=[]
    for label,mask in zip(('production','moderate','relaxed'),masks[:3]):
        h,w=mask.shape
        active=np.flatnonzero(mask[:,:8].sum(1)>=4)
        xs=np.flatnonzero(mask.sum(0)>=max(2,round(h*.3)))
        estimate=_fill_from_mask(mask)
        result.append(dict(profile=label,anchor_rows=len(active),required_anchor_rows=max(5,(3*h+4)//5),
            anchor_contiguous=bool(len(active) and active[-1]-active[0]+1==len(active)),
            qualifying_columns=len(xs),first_column=int(xs[0]) if len(xs) else None,
            last_column=int(xs[-1]) if len(xs) else None,
            maximum_gap=int(np.diff(xs).max()) if len(xs)>1 else None,
            estimate=estimate,compatible=compatible_pair(pair,estimate)))
    weaker,reason=paired_endpoint_fraction(*masks[1:3])
    # Describe a narrow moderate-colour band separately from relaxed
    # background extensions. This is an observation, not a recovery rule.
    production,moderate,relaxed=masks[:3]
    rows=np.flatnonzero(moderate.any(1))
    cols=np.flatnonzero(moderate.any(0))
    end=int(cols[-1])+1 if len(cols) else None
    relaxed_tail=int(relaxed[:,end:].sum()) if end is not None else None
    tail_in_band=int(relaxed[rows,end:].sum()) if end is not None else None
    band=dict(production_empty=not bool(production.any()),moderate_nonempty_rows=len(rows),
              moderate_rows_contiguous=bool(len(rows) and rows[-1]-rows[0]+1==len(rows)),
              moderate_last_column_exclusive=end,
              moderate_max_gap=int(np.diff(cols).max()) if len(cols)>1 else None,
              relaxed_pixels_after_moderate_end=relaxed_tail,
              relaxed_pixels_after_end_in_moderate_rows=tail_in_band)
    return dict(profiles=result,band_observation=band,endpoint_segments=endpoint_segment_audit(masks,pair),row_endpoints=row_endpoint_audit(masks),weaker_pair=dict(estimate=weaker,reason=reason,
                    compatible=compatible_pair(pair,weaker)),
                scope='Offline geometry only; weaker paired masks and individual estimates have no live authority.')

def replay_report(report,*,recent=False,glyph_coverage=False,collector=None):
    coverage=collector
    if glyph_coverage and coverage is None:
        from vital_glyph_coverage import VitalGlyphCoverage
        coverage=VitalGlyphCoverage()
    results=[];seen=set();claims={};counts=Counter();dark_counts=Counter()
    for category,kind,row in observations(report,recent=recent):
        result=dict(index=len(results)+1,cohort=category,kind=kind,duplicate=False)
        try:
            fill=row if category=='missing' else row.get('fill_colour_comparison')
            numeric=row if category=='native' else row.get('numeric_comparison')
            pair,current,numeric_replay=numeric_claim(numeric)
            result['numeric_replay']=numeric_replay
            if category=='control' and valid_pair(row.get('pair'))!=pair:
                raise ValueError('Control claim mismatch')
            if fill is None:
                result['status']='fill_unavailable'
            elif not isinstance(fill,dict):raise ValueError('Invalid fill comparison')
            else:
                masks=fill_masks(fill,kind)
                identity=(kind,masks[0].shape,*(np.packbits(m).tobytes() for m in masks[:2]))
                key=(identity,pair)
                production=_fill_from_mask(masks[0])
                endpoint,reason=paired_endpoint_fraction(*masks[:2])
                recorded=fill['profiles'][0].get('candidate_fraction')
                if recorded!=production:raise ValueError('Production fill mismatch')
                comparison=fill.get('paired_endpoint_comparison')
                if comparison is not None and (not isinstance(comparison,dict) or
                        comparison.get('candidate_fraction')!=endpoint or comparison.get('geometry_reason')!=reason):
                    raise ValueError('Paired endpoint mismatch')
                result.update(production=production,endpoint=endpoint,endpoint_reason=reason,
                              production_compatible=compatible_pair(pair,production),dark_profiles=len(masks)==5,
                              current_native_endpoint_compatible=compatible_pair(current,endpoint))
                result['status']=('numeric_unavailable' if pair is None else 'endpoint_abstained' if endpoint is None else
                                  'compatible' if compatible_pair(pair,endpoint) else 'incompatible')
                if category=='control' and not result['production_compatible']:
                    raise ValueError('Production control mismatch')
                if len(masks)==5:
                    result['dark_geometry_comparison']=dark_geometry_comparison(masks[3:],pair)
                    for item in result['dark_geometry_comparison']:
                        dark_counts[category,kind,item['profile'],item['status'],item['near_full_incompatible']]+=1
                result['profile_geometry_audit']=profile_geometry_audit(masks,pair)
                result['duplicate']=key in seen;seen.add(key)
                claims.setdefault(identity,set()).add(pair)
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
            result=dict(index=result['index'],cohort=category,kind=kind,duplicate=False,status='invalid_observation')
        if coverage is not None and result['status']!='invalid_observation':
            coverage.inspect_record(numeric,kind,sample_id=result['index'])
        results.append(result);counts[result['status']]+=1
    report=dict(schema=1,scope='Retained masks and recorded native digit claims, not independent truth. Current exact threshold decoding is compared separately; compatibility status uses recorded claims. Dark geometry comparisons are research-only observation counts, not deduplicated paired-mask claims or live recovery candidates. No capture, OCR or live authority.',
                dark_comparison_counts=[dict(cohort=c,kind=k,profile=p,status=s,near_full_incompatible=f,count=n)
                                        for (c,k,p,s,f),n in sorted(dark_counts.items())],
                numeric_replay_counts=dict(Counter(r['numeric_replay'] for r in results if 'numeric_replay' in r)),
                observations=len(results),counts=dict(counts),distinct_paired_mask_claims=len(seen),
                distinct_paired_masks=len(claims),multiple_numeric_claim_masks=sum(len(v-{None})>1 for v in claims.values()),
                details=results)
    if coverage is not None:report['vital_glyph_review']=coverage.summary()
    return report

def replay_archive(path,*,glyph_coverage=False,collector=None):
    path=Path(path)
    if not 0<path.stat().st_size<=MAX_ARCHIVE:raise ValueError('Unsupported diagnostic ZIP size')
    with zipfile.ZipFile(path) as archive:
        names=archive.namelist()
        if len(names)>MAX_MEMBERS or len(names)!=len(set(names)):raise ValueError('Invalid archive members')
        if 'l2-vital-evidence.json' in names:
            report=json.loads(read_member(archive,'l2-vital-evidence.json',MAX_REPORT))
            return replay_report(report,recent=True,glyph_coverage=glyph_coverage,collector=collector)
        if 'l2-tahoma-diagnostics.json' in names:
            report=json.loads(read_member(archive,'l2-tahoma-diagnostics.json',MAX_REPORT))
            if not isinstance(report,dict):raise ValueError('Invalid recognition report')
            return replay_report(report.get('vital_native_misses',{}),glyph_coverage=glyph_coverage,collector=collector)
        raise ValueError('No vital evidence report')

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('--glyph-coverage',action='store_true',help='Rank unresolved HP and MP glyph shapes separately')
    args=parser.parse_args(argv)
    try:report=replay_archive(args.archive,glyph_coverage=args.glyph_coverage)
    except (ValueError,OSError,KeyError,zipfile.BadZipFile,TypeError):
        parser.exit(2,'Invalid or unsupported vital evidence archive.\n')
    print(json.dumps(report,indent=2))
    return int(not report['observations'] or bool(report['counts'].get('invalid_observation')) or
               bool(report['numeric_replay_counts'].get('changed')))

if __name__=='__main__':raise SystemExit(main())
