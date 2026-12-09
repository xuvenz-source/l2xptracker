"""Local, independently reviewed target evidence labelling utilities."""
import argparse,hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from glyph_core import column_spans
from target_evidence import read_evidence,read_bundle_evidence
from target_tracking import clean_target,name_crop
from target_glyphs import prepared_name,TargetGlyphProfile

SCHEMA=1


def sample_identity(meta):
    # Bind labels to both pixels and geometry, not a mutable ZIP filename.
    fields={k:meta[k] for k in ('id','captured','width','height','name','sha256')}
    return hashlib.sha256(json.dumps(fields,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def source_identity(samples):
    return hashlib.sha256(''.join(sample_identity(m) for m,_ in samples).encode()).hexdigest()


def label_template(samples):
    return dict(schema=SCHEMA,source=source_identity(samples),labels={
        str(m['id']):dict(identity=sample_identity(m),state=None,name=None,groups=[])
        for m,_ in samples})


def validated_labels(samples,document):
    """Yield only explicit reviewed labels; never infer from OCR."""
    if (not isinstance(document,dict) or set(document)!={'schema','source','labels'}
            or type(document['schema']) is not int or document['schema']!=SCHEMA
            or document['source']!=source_identity(samples)
            or not isinstance(document['labels'],dict)):
        raise ValueError('Labels do not belong to this target evidence')
    by_id={str(m['id']):(m,frame) for m,frame in samples}
    if set(document['labels'])-set(by_id):raise ValueError('Unknown label sample ID')
    reviewed=[]
    for key,(meta,frame) in by_id.items():
        if key not in document['labels']:continue
        label=document['labels'][key]
        if (not isinstance(label,dict) or not {'identity','state','name','groups'}<=set(label)
                or set(label)-{'identity','state','name','groups','word_groups'}
                or label['identity']!=sample_identity(meta)
                or not isinstance(label['groups'],list) or len(label['groups'])>64):
            raise ValueError('Invalid or mismatched sample label')
        state=label['state'];name=label['name'];groups=label['groups']
        partial=label.get('word_groups',{})
        if not isinstance(partial,dict) or len(partial)>16 or (groups and partial):
            raise ValueError('Invalid target word training selection')
        if any(not isinstance(k,str) or not k.isascii() or not k.isdecimal()
                or len(k)>2 or str(int(k))!=k or not 0<=int(k)<16
                or not isinstance(v,list) or not 1<=len(v)<=64
                for k,v in partial.items()):
            raise ValueError('Invalid target word training keys or groups')
        if state not in (None,'target','no_target','unreadable'):
            raise ValueError('Invalid sample state')
        if state=='target':
            if clean_target(name) is None or clean_target(name)!=name:
                raise ValueError('Target needs independent exact name')
            if partial:
                # Validate geometry and complete selected words before any
                # replay trains a shared profile. A fresh temporary profile
                # cannot mutate another sample or the evaluation partition.
                if not TargetGlyphProfile().learn_words(name_crop(frame,meta['name']),name,
                        {int(k):v for k,v in partial.items()}):
                    raise ValueError('Target word training budget exceeded')
        elif name is not None or groups or partial:
            raise ValueError('Only target labels can include names or glyph groups')
        if state is not None:reviewed.append((meta,frame,label))
    return reviewed


def train_label(profile,crop,label):
    """Apply only the explicitly reviewed training selection."""
    if label['state']!='target':return False
    partial=label.get('word_groups',{})
    if partial:
        if label['groups']:raise ValueError('Mixed full and partial target training')
        return profile.learn_words(crop,label['name'],{int(k):v for k,v in partial.items()})
    return bool(label['groups']) and profile.learn(crop,label['name'],label['groups'])


def load_labels(samples,path):
    return validated_labels(samples,read_label_document(path))


def read_label_document(path):
    """Bound the actual bytes read and reject duplicate keys at every level."""
    with Path(path).open('rb') as source:
        raw=source.read(256*1024+1)
    if len(raw)>256*1024:raise ValueError('Target label file too large')
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:raise ValueError('Duplicate JSON label key')
            result[k]=v
        return result
    return json.loads(raw.decode('utf-8'),object_pairs_hook=unique)


def review_image(meta,frame):
    """Native crop plus enlarged binary masks with tight-ink column ruler."""
    crop=name_crop(frame,meta['name'])
    prepared=prepared_name(crop)
    scale=6
    frame_view=Image.fromarray(frame).resize((meta['width']*2,meta['height']*2),Image.Resampling.NEAREST)
    crop_view=Image.fromarray(crop).resize((crop.shape[1]*scale,crop.shape[0]*scale),Image.Resampling.NEAREST)
    width=max(560,frame_view.width+20,crop_view.width+20)
    height=frame_view.height+crop_view.height+80
    if prepared is not None:
        height+=2*(prepared[0].shape[0]*scale+36)
        if prepared[0].shape[0]==10:height+=54
    out=Image.new('RGB',(width,height),'#181c23');draw=ImageDraw.Draw(out)
    draw.text((10,8),f"Sample {meta['id']} | {meta['captured']} | independent review",fill='white')
    y=28;out.paste(frame_view,(10,y));y+=frame_view.height+16
    draw.text((10,y),'Native name crop (6x)',fill='white');y+=14
    out.paste(crop_view,(10,y));y+=crop_view.height+14
    if prepared is None:
        draw.text((10,y),'Unsupported or empty native glyph geometry; do not label groups.',fill='white')
    else:
        if prepared[0].shape[0]==10:
            spans=column_spans(np.flatnonzero(prepared[0].any(0)),4)
            draw.text((10,y),'Reviewed 10px layout: numbered word spans, no inferred spelling',fill='white')
            y+=16
            for i,(a,b) in enumerate(spans):
                x1,x2=10+a*scale,10+b*scale-1
                draw.rectangle((x1,y,x2,y+10),outline='#9AC4E8')
                draw.text((x1,y+12),str(i),fill='#9AC4E8')
            y+=26
            draw.text((10,y),'Use tight full-name column coordinates; label only complete reviewed words.',fill='white')
            y+=12
        for threshold,mask in zip((160,190),prepared[:2]):
            draw.text((10,y),f'Threshold {threshold}: tight ink columns, right boundary exclusive',fill='white')
            y+=16
            image=Image.fromarray(np.where(mask,255,0).astype(np.uint8)).convert('RGB')
            out.paste(image.resize((mask.shape[1]*scale,mask.shape[0]*scale),Image.Resampling.NEAREST),(10,y))
            y+=mask.shape[0]*scale
            for x in range(0,mask.shape[1]+1,5):
                draw.line((10+x*scale,y,10+x*scale,y+4),fill='white')
                draw.text((10+x*scale,y+5),str(x),fill='white')
            y+=20
    return out


def prepare_review(samples,directory):
    """Create a new local review directory; never overwrite edited labels."""
    directory=Path(directory)
    directory.mkdir(parents=False,exist_ok=False)
    for meta,frame in samples:
        review_image(meta,frame).save(directory/f"sample-{meta['id']:06d}.png")
    (directory/'labels.json').write_text(json.dumps(label_template(samples),indent=2),encoding='utf-8')
    return directory


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence')
    parser.add_argument('directory',help='New directory for review PNGs and blank labels.json')
    parser.add_argument('--bundle',action='store_true')
    args=parser.parse_args()
    samples=read_bundle_evidence(args.evidence) if args.bundle else read_evidence(args.evidence)
    print(prepare_review(samples,args.directory))


if __name__=='__main__':main()
