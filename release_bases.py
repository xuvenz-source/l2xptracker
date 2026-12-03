"""Select bounded public base releases for direct-to-latest deltas."""
import argparse,json,sys
from updater import version_key,MAX_ZIP
from version import zip_name
MAX_BASES=8
MAX_EXPERIMENTAL_BASES=3

def select_bases(pages,target,limit=None,*,channel='stable'):
    if channel not in ('stable','experimental'):raise ValueError('Unsupported channel')
    cap=MAX_EXPERIMENTAL_BASES if channel=='experimental' else MAX_BASES
    limit=cap if limit is None else max(0,min(limit,cap))
    newest=version_key(target);found={}
    for page in pages:
        for release in page:
            if release.get('draft') or bool(release.get('prerelease'))!=(channel=='experimental'):continue
            tag=release.get('tag_name','')
            if not isinstance(tag,str) or not tag.startswith('v'):continue
            version=tag
            if channel=='experimental':
                if not tag.endswith('-experimental'):continue
                version=tag.removesuffix('-experimental')
            try:key=version_key(version)
            except ValueError:continue
            if key>=newest:continue
            name=zip_name(version[1:]);assets=release.get('assets',[])
            full=[a for a in assets if a.get('name')==name and a.get('state')=='uploaded' and type(a.get('size')) is int and 0<a['size']<=MAX_ZIP]
            sums=[a for a in assets if a.get('name')==name+'.sha256' and a.get('state')=='uploaded' and type(a.get('size')) is int and 0<a['size']<4096]
            if len(full)==1 and len(sums)==1:found[tag]=key
    return sorted(found,key=lambda tag:(found[tag],tag),reverse=True)[:limit]

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('target');parser.add_argument('--channel',choices=('stable','experimental'),default='stable')
    args=parser.parse_args()
    for tag in select_bases(json.load(sys.stdin),args.target,channel=args.channel):print(tag)
