"""Keep the newest three published experimental releases; never delete tags."""
import argparse,json,re,subprocess

KEEP=3
TAG=re.compile(r'v(\d+)\.(\d+)(?:\.(\d+))?-experimental\Z')

def experimental(release):
    tag=release.get('tag_name')
    match=TAG.fullmatch(tag) if isinstance(tag,str) else None
    if match and release.get('draft') is False and release.get('prerelease') is True:
        return tuple(int(x or 0) for x in match.groups())
    return None

def downloadable(release):
    name='L2_Legacy_Tracker_'+release['tag_name'].removesuffix('-experimental')+'_Windows_x64_Portable.zip'
    assets=release.get('assets',[])
    return all(sum(a.get('name')==n and a.get('state')=='uploaded' and type(a.get('size')) is int
                   and 0<a['size']<cap for a in assets)==1
               for n,cap in ((name,2**31),(name+'.sha256',4096)))

def plan(pages):
    ranked=[];ids=set();versions=set()
    for page in pages:
        for release in page:
            key=experimental(release)
            if key is None:continue
            ident=release.get('id')
            if type(ident) is not int or ident<=0 or ident in ids or key in versions:
                raise ValueError('Ambiguous experimental release identity; refusing to prune.')
            ids.add(ident);versions.add(key);ranked.append((key,release))
    ranked.sort(key=lambda row:row[0],reverse=True)
    keep=[r for _,r in ranked[:KEEP]]
    remove=[r for _,r in reversed(ranked[KEEP:])]
    if remove and not all(downloadable(r) for r in keep):
        raise ValueError('Retained experimental releases lack complete portable assets; refusing to prune.')
    return keep,remove

def api(repo,path,*args):
    result=subprocess.run(['gh','api',f'repos/{repo}/{path}',*args],check=True,capture_output=True,text=True)
    return json.loads(result.stdout) if result.stdout.strip() else None

def execute(repo,apply=False):
    pages=api(repo,'releases?per_page=100','--paginate','--slurp')
    keep,remove=plan(pages)
    print('Keep: '+', '.join(r['tag_name'] for r in keep),flush=True)
    print(f'{"Delete" if apply else "Would delete"} {len(remove)} experimental releases (tags preserved).',flush=True)
    if not apply:return
    for r in remove:
        current=api(repo,f'releases/{r["id"]}')
        if (current.get('id')!=r['id'] or current.get('tag_name')!=r['tag_name']
                or experimental(current) is None):
            raise ValueError('Release changed during pruning; stop before deleting it.')
        api(repo,f'releases/{r["id"]}','--method','DELETE')
        print('Deleted '+r['tag_name'],flush=True)
    after,remaining=plan(api(repo,'releases?per_page=100','--paginate','--slurp'))
    if remaining or [r['id'] for r in after]!=[r['id'] for r in keep]:
        raise RuntimeError('Experimental release set changed during cleanup; inspect before retrying.')
    print(f'Confirmed {len(after)} retained published experimental releases.',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository');p.add_argument('--apply',action='store_true')
    a=p.parse_args();execute(a.repository,a.apply)
