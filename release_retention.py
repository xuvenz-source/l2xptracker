"""Bounded experimental download retention, independent of stable releases.

Default is plan-only. Apply is intended for the serialized experimental
publisher after the newest tested portable package has been published.
Delete release records/assets by ID, never Git tags or branches.
"""
import argparse
import json
import re
import subprocess

KEEP=3
TAG=re.compile(r'v(\d{1,5})\.(\d{1,5})(?:\.(\d{1,5}))?-experimental')

def version(tag):
    m=TAG.fullmatch(tag) if isinstance(tag,str) else None
    return tuple(int(x or 0) for x in m.groups()) if m else None

def published_experimental(release):
    return (release.get('draft') is False and release.get('prerelease') is True
            and isinstance(release.get('published_at'),str) and bool(release['published_at'])
            and version(release.get('tag_name')) is not None)

def ready(release):
    name='L2_Legacy_Tracker_'+release['tag_name'].removesuffix('-experimental')+'_Windows_x64_Portable.zip'
    assets=release.get('assets',[])
    for filename in (name,name+'.sha256'):
        found=[a for a in assets if a.get('name')==filename]
        if len(found)!=1:return False
        a=found[0]
        if a.get('state')!='uploaded' or type(a.get('size')) is not int or a['size']<=0:return False
        if filename.endswith('.sha256') and a['size']>=4096:return False
    return True

def plan(pages,target):
    """Fail closed on ambiguous inventory or a missing/unready newest package."""
    if version(target) is None:raise ValueError('Invalid experimental target')
    candidates=[];ids=set();versions=set()
    for page in pages:
        if not isinstance(page,list):raise ValueError('Incomplete release inventory')
        for item in page:
            if not isinstance(item,dict):raise ValueError('Invalid release record')
            if not published_experimental(item):continue
            rid=item.get('id');key=version(item['tag_name'])
            if type(rid) is not int or rid<=0 or rid in ids or key in versions:
                raise ValueError('Ambiguous experimental inventory')
            ids.add(rid);versions.add(key);candidates.append(item)
    candidates.sort(key=lambda r:version(r['tag_name']),reverse=True)
    if not candidates or candidates[0]['tag_name']!=target:
        raise ValueError('Retention target is not the newest published experimental release')
    retained=candidates[:KEEP]
    if not all(ready(r) for r in retained):
        raise ValueError('Retained rollback package or checksum is missing')
    return dict(keep=[dict(id=r['id'],tag=r['tag_name']) for r in retained],
                remove=[dict(id=r['id'],tag=r['tag_name']) for r in reversed(candidates[KEEP:])])

def gh_json(*args):
    return json.loads(subprocess.check_output(['gh','api',*args],text=True))

def inventory(repo):
    return gh_json('repos/'+repo+'/releases?per_page=100','--paginate','--slurp')

def run(repo,target,*,apply=False):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):
        raise ValueError('Invalid repository')
    result=plan(inventory(repo),target)
    print(json.dumps(result,indent=2),flush=True)
    if not apply:return result
    # Revalidate inventory before every deletion. The publisher uses the
    # same concurrency group, but manual changes must also fail closed.
    for candidate in result['remove']:
        fresh=plan(inventory(repo),target)
        if candidate not in fresh['remove'] or fresh['keep']!=result['keep']:
            raise ValueError('Retention inventory changed; rerun planning')
        path='repos/'+repo+'/releases/'+str(candidate['id'])
        record=gh_json(path)
        if (record.get('id')!=candidate['id'] or record.get('tag_name')!=candidate['tag']
                or not published_experimental(record)):
            raise ValueError('Release changed before removal')
        subprocess.run(['gh','api','--method','DELETE',path],check=True)
        print('Removed experimental release '+candidate['tag']+'; Git tag retained.',flush=True)
    final=plan(inventory(repo),target)
    if final['remove'] or final['keep']!=result['keep']:
        raise ValueError('Retention verification failed')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo');parser.add_argument('target')
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    run(args.repo,args.target,apply=args.apply)
