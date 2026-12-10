"""Explicit local L2Hub catalogue compiler. Never called by the tracker.

Requires Python 3.10+ and Pillow. Obey source access conditions and robots.txt;
do not retry blocked requests or bypass challenges. No automatic uploads.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser

HOST = 'https://l2hub.info'
AGENT = 'L2LegacyTrackerPersonalIconImporter'
CHRONICLES = ('lu4','c1','c2','c3','c4','c5','il','ct1','gf')
ICON_PATH = re.compile(r'/s/icons/[A-Za-z0-9_.-]+\.png\Z', re.I)
PAGE_LIMIT = 2_000_000
ICON_LIMIT = 1024*1024
MANIFEST_LIMIT = 2*1024*1024
MAX_PAGES = 250


def key(name):
    return ' '.join(name.split()).casefold()


def scoped_url(value, base, pattern):
    u = urlsplit(urljoin(base, value))
    if (u.scheme != 'https' or u.netloc != 'l2hub.info' or u.fragment
            or not pattern.fullmatch(u.path) or u.query):
        return None
    return HOST + u.path


class ItemRows(HTMLParser):
    """Extract name, item slug and icon from the same physical table row."""
    def __init__(self, chronicle):
        super().__init__(convert_charrefs=True)
        self.item_path = re.compile('/'+re.escape(chronicle)+r"/items/(?:[A-Za-z0-9_.~!$&'()*+,;=:@-]|%[0-9A-Fa-f]{2})+\Z")
        self.rows=[];self.inside=False;self.links=[];self.icons=set();self.anchor=None
        self.next_pages=set();self.chronicle=chronicle;self.skipped=0
        self.base=HOST+'/'+chronicle+'/items'
        self.text=[]

    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=='tr':
            self.inside=True;self.links=[];self.icons=set();self.anchor=None;self.has_item_link=False
        if tag=='a':
            href=a.get('href') or ''
            u=urlsplit(urljoin(self.base,href))
            if (u.scheme=='https' and u.netloc=='l2hub.info'
                    and u.path=='/'+self.chronicle+'/items'
                    and re.fullmatch(r'p=[0-9]+',u.query)):
                self.next_pages.add(int(u.query[2:]))
            if not self.inside:return
            if (u.scheme=='https' and u.netloc=='l2hub.info' and u.path.startswith('/'+self.chronicle+'/items/')):
                self.has_item_link=True
            item=scoped_url(href,self.base,self.item_path)
            icon=scoped_url(href,self.base,ICON_PATH)
            if icon:self.icons.add(icon)
            self.anchor=(item,[]) if item else None
        if tag=='img' and self.inside:
            for attr in ('src','data-src'):
                icon=scoped_url(a.get(attr) or '',self.base,ICON_PATH)
                if icon:self.icons.add(icon)

    def handle_data(self, data):
        self.text.append(data)
        if self.anchor is not None:self.anchor[1].append(data)

    def handle_endtag(self, tag):
        if tag=='a' and self.anchor is not None:
            url,parts=self.anchor
            name=' '.join(''.join(parts).split())
            if name and len(name)<=256:self.links.append((url,name))
            self.anchor=None
        if tag=='tr' and self.inside:
            links=set(self.links)
            if len(links)==1 and len(self.icons)==1:
                url,name=next(iter(links))
                self.rows.append((url,name,next(iter(self.icons))))
            elif self.has_item_link:self.skipped+=1
            self.inside=False;self.anchor=None


def parse_page(html,chronicle):
    parser=ItemRows(chronicle);parser.feed(html);parser.close()
    # The public listing displays a range and total. Require that the
    # declared row count agrees with the extracted table before activation.
    text=' '.join(' '.join(parser.text).split())
    ranges=set(tuple(int(x.replace(',','')) for x in m)
               for m in re.findall(r'\b([0-9,]+)\s*[-–]\s*([0-9,]+)\s+of\s+([0-9,]+)\b',text,re.I))
    summary=next(iter(ranges)) if len(ranges)==1 else None
    return parser.rows,parser.next_pages,parser.skipped,summary


def atomic_bytes(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.catalogue-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(data);out.flush();os.fsync(out.fileno())
        os.replace(name,path)
    finally:
        Path(name).unlink(missing_ok=True)


def json_bytes(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode('utf-8')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


class Site:
    def __init__(self,delay):
        self.opener=build_opener(NoRedirect())
        self.delay=max(1.,delay);self.last=None
        self.robots=RobotFileParser(HOST+'/robots.txt')
        raw=self._get(HOST+'/robots.txt',128*1024)
        lines=raw.decode('utf-8-sig').splitlines()
        if not any(re.match(r'^\s*User-agent\s*:',line,re.I) for line in lines):
            raise ValueError('Unrecognized robots.txt; do not continue automatically')
        self.robots.parse(lines)
        wait=self.robots.crawl_delay(AGENT) or self.robots.crawl_delay('*') or 0
        rate=self.robots.request_rate(AGENT) or self.robots.request_rate('*')
        if rate:
            if rate.requests<=0:raise ValueError('Invalid robots request rate')
            wait=max(wait,rate.seconds/rate.requests)
        self.delay=max(self.delay,wait)

    def _get(self,url,limit):
        if self.last is not None:time.sleep(max(0,self.delay-(time.monotonic()-self.last)))
        self.last=time.monotonic()
        request=Request(url,headers={'User-Agent':AGENT})
        with self.opener.open(request,timeout=25) as response:
            data=response.read(limit+1)
        if not 0<len(data)<=limit:raise ValueError('Empty or oversized response: '+url)
        return data

    def get(self,url,limit):
        if not self.robots.can_fetch(AGENT,url):raise PermissionError('robots.txt disallows '+url)
        return self._get(url,limit)


def checked_png(data):
    from PIL import Image
    with Image.open(io.BytesIO(data),formats=['PNG']) as img:
        if img.format!='PNG' or not 1<=img.width<=256 or not 1<=img.height<=256 or getattr(img,'n_frames',1)!=1:
            raise ValueError('Invalid icon PNG')
        img.load()
    return data


def compile_manifest(records, filenames):
    """Ambiguous names fail closed unless all observed records share artwork."""
    names={}
    for _,name,url in records:
        bucket=names.setdefault(key(name),[name,set()])
        bucket[1].add(filenames.get(url))
    return ({name:next(iter(files)) for name,files in names.values() if len(files)==1 and None not in files},
            sum(len(files-{None})>1 for _,files in names.values()))


def compile_catalogue(site,root,chronicle,max_pages=MAX_PAGES):
    if chronicle not in CHRONICLES or not 1<=max_pages<=MAX_PAGES:raise ValueError('Invalid scope')
    root=Path(root).resolve()
    catalogue=root/'catalogue'/chronicle
    records=[];seen=set();page=1;skipped=0;page_signatures=set()
    expected_total=None;last_end=0
    while True:
        url=f'{HOST}/{chronicle}/items'+(f'?p={page}' if page>1 else '')
        rows,links,unmapped,summary=parse_page(site.get(url,PAGE_LIMIT).decode('utf-8'),chronicle)
        if summary is None:raise ValueError(f'Unrecognized listing range on page {page}')
        start,end,total=summary
        if (start!=last_end+1 or not start<=end<=total or end-start+1!=len(rows)+unmapped
                or expected_total is not None and total!=expected_total):
            raise ValueError(f'Inconsistent listing range or row count on page {page}')
        expected_total=total;last_end=end
        skipped+=unmapped
        if not rows:raise ValueError(f'No valid item/icon rows on page {page}; stop before publishing')
        signature=tuple(rows)
        if signature in page_signatures:raise ValueError('Repeated item page; stop before publishing')
        page_signatures.add(signature)
        for row in rows:
            if row not in seen:seen.add(row);records.append(row)
        print(f'Page {page}: {len(records)} item records; {skipped} unmapped rows',flush=True)
        if last_end==expected_total:
            if any(n>page for n in links):raise ValueError('Unexpected pagination beyond declared total')
            break
        if page+1 not in links:raise ValueError('Missing next page before declared total')
        if page>=max_pages:raise ValueError('Page limit reached before final page')
        page+=1
    # Fetch only once per unique icon URL, reuse verified previous URL cache.
    # Separate source metadata from the reader's name-to-PNG manifest.
    cachefile=catalogue/'source-cache.json'
    cached={}
    if cachefile.is_file():
        try:
            if cachefile.stat().st_size<=2_000_000:
                cached=json.loads(cachefile.read_text(encoding='utf-8'))
                if not isinstance(cached,dict):cached={}
        except (OSError,ValueError):pass
    filenames={};missing={}
    urls=sorted({url for _,_,url in records})
    for i,url in enumerate(urls,1):
        file=cached.get(url)
        if isinstance(file,str) and re.fullmatch(r'icon-[a-f0-9]{64}\.png',file):
            path=catalogue/file
            if not path.is_symlink() and path.is_file() and path.stat().st_size<=ICON_LIMIT:
                try:
                    raw=checked_png(path.read_bytes())
                    if hashlib.sha256(raw).hexdigest()==file[5:-4]:
                        filenames[url]=file
                        continue
                except (OSError,ValueError):pass
        try:raw=checked_png(site.get(url,ICON_LIMIT))
        except HTTPError as exc:
            # Only a definitive missing artwork response is recoverable.
            # Access denials, throttling, malformed images and transport errors stop the run.
            if exc.code not in (404,410):raise
            missing[url]=exc.code
            print(f'Unavailable icon ({exc.code}): {url}',flush=True)
            continue
        file='icon-'+hashlib.sha256(raw).hexdigest()+'.png'
        destination=catalogue/file
        if destination.is_symlink():raise ValueError('Unsafe icon destination')
        if not destination.is_file() or destination.stat().st_size!=len(raw) or destination.read_bytes()!=raw:
            atomic_bytes(destination,raw)
        filenames[url]=file
        # Resume on interruption without rewriting manual artwork.
        cached[url]=file
        atomic_bytes(cachefile,json_bytes(cached))
        if i%50==0 or i==len(urls):print(f'Icons: {i}/{len(urls)}',flush=True)
    manifest,ambiguous=compile_manifest(records,filenames)
    if not manifest:raise ValueError('No unambiguous artwork mappings')
    data=json_bytes(manifest)
    if len(data)>MANIFEST_LIMIT:raise ValueError('Catalogue exceeds tracker manifest limit')
    provenance=dict(source=HOST,chronicle=chronicle,pages=page,declared_item_rows=expected_total,item_records=len(records),
                    mapped_names=len(manifest),ambiguous_names=ambiguous,skipped_item_rows=skipped,
                    unique_images=len(set(filenames.values())),icon_urls=len(urls),
                    unavailable_icon_urls=len(missing),unavailable_item_records=sum(i in missing for _,_,i in records),
                    unavailable_names=len({key(n) for _,n,i in records if i in missing}),
                    records=[dict(item_url=u,name=n,icon_url=i,file=filenames.get(i),
                                  **({'missing_http_status':missing[i]} if i in missing else {})) for u,n,i in records])
    atomic_bytes(catalogue/'provenance.json',json_bytes(provenance))
    atomic_bytes(catalogue/'manifest.json',data)
    atomic_bytes(root/'active-catalogue.json',json_bytes({'chronicle':chronicle}))
    return {k:v for k,v in provenance.items() if k!='records'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--chronicle',choices=CHRONICLES,default='c1')
    p.add_argument('--root',type=Path,default=Path(os.environ.get('LOCALAPPDATA') or Path.home())/'L2LegacyTracker'/'item-icons')
    p.add_argument('--delay',type=float,default=2.)
    p.add_argument('--confirm-permitted',action='store_true',help='Confirm source access conditions permit this personal bulk import')
    args=p.parse_args()
    if not args.confirm_permitted:p.error('Check source access conditions before using --confirm-permitted')
    if not 1<=args.delay<=120:p.error('Delay must be 1–120 seconds')
    try:
        print(json.dumps(compile_catalogue(Site(args.delay),args.root,args.chronicle),indent=2))
    except (OSError,ValueError) as exc:p.exit(1,f'Import stopped: {exc}\n')


if __name__=='__main__':main()
