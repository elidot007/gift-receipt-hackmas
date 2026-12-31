"""Read published release manifests and report which family computers have an exact package."""
from argparse import ArgumentParser
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.parse import urlsplit
from urllib.error import HTTPError,URLError
from datetime import datetime,timezone
from json import loads,dumps
import re,sys,time,os,subprocess
from tempfile import NamedTemporaryFile
PROJECTS={'terminal':'cli/cli','editor':'zed-industries/zed'}
DEVICES={'Windows x64':r'(?:windows[-_]amd64\.(?:msi|zip)|Zed-x86_64\.exe)$','Intel Mac':r'(?:macOS[-_]amd64|macOS[-_]x86_64|mac[-_]x86_64|Zed-x86_64)\.(?:zip|dmg)$',
         'Apple silicon':r'(?:macOS[-_]arm64|macOS[-_]aarch64|mac[-_]aarch64|Zed-aarch64)\.(?:zip|dmg)$','Linux x64':r'linux[-_](?:x86_64|amd64)\.tar\.gz$'}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('redirect refused')

def checked_gateway(result, approved):
    if result.get('match') != 'connected' or len(result.get('candidates') or []) > 1:
        raise ValueError('need one connected account')
    base = result['connector']['gateway_base_url']
    if not approved or not isinstance(base, str) or base != approved:
        raise ValueError('review and pin the intended connector')
    parts = urlsplit(base)
    if (parts.scheme != 'http' or parts.netloc != 'sprite.internal'
            or parts.geturl() != base or parts.query or parts.fragment
            or not re.fullmatch(r'/v1/gateway/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+/?', parts.path)
            or parts.path.rstrip('/') == '/v1/gateway/list'):
        raise ValueError('unexpected gateway')
    return base.rstrip('/') + '/'

def sprite_root():
    result = subprocess.run(['sprite-env','connectors','find','api.github.com'],
                            stdin=subprocess.DEVNULL, capture_output=True,
                            timeout=10, check=True)
    return checked_gateway(loads(result.stdout), os.environ.get('GIFT_APPROVED_GATEWAY'))

def read(project,transport):
    if transport == 'sprite':
        root = sprite_root()
        opener = build_opener(ProxyHandler({}), NoRedirect())
    elif transport == 'public':
        root = 'https://api.github.com/'
        opener = build_opener(NoRedirect())
    else:
        raise ValueError('unknown transport')
    uri=root+'repos/'+PROJECTS[project]+'/releases?per_page=12'
    req=Request(uri,headers={'Accept':'application/vnd.github+json','User-Agent':'gift-receipt-hackmas'})
    with opener.open(req,timeout=18) as r:
        if r.url!=uri or r.status!=200:raise ValueError('unexpected endpoint')
        b=r.read(4000001)
        if len(b)>4000000:raise ValueError('manifest too large')
        data=loads(b)
    if not isinstance(data,list):raise ValueError('missing release list')
    seen={}
    for x in data:
        if x['draft'] or x['prerelease'] or not x['published_at']:continue
        tag=x['tag_name']
        if not re.fullmatch(r'v?\d+(?:\.\d+){1,3}',tag):continue
        if not x['assets'] or len(x['assets'])>=100:continue
        published=datetime.fromisoformat(x['published_at'].replace('Z','+00:00'))
        assets=sorted({a['name'] for a in x['assets'] if a['state']=='uploaded' and a['size']>0 and re.fullmatch(r'[a-zA-Z0-9_.+-]{2,164}',a['name'])})
        if assets:seen[tag]={'tag':tag,'date':published.isoformat(),'files':assets}
    releases=sorted(seen.values(),key=lambda x:x['date'],reverse=True)
    if len(releases)<2:raise ValueError('need two stable manifests')
    return releases[:2]
def candidates(row,pattern):
    return [x for x in row['files'] if not re.search('remote[-_]server|bwrap|debug|symbols',x,re.I) and re.search('(?:^|[_-])'+pattern,x,re.I)]
def evaluate(rows):
    result={}
    for device,pattern in DEVICES.items():
        a,b=[candidates(r,pattern) for r in rows]
        action='package listed' if a else 'hold for review' if b else 'no exact match'
        result[device]={'action':action,'now':a,'previous':b}
    return result
def report(project,transport,folder):
    rows=read(project,transport)
    target=folder/(project+'-'+transport+'.json')
    old=loads(target.read_text('utf8')) if target.is_file() else None
    if old is not None and (old['source'] != transport or old['repo'] != PROJECTS[project]):
        raise ValueError('previous receipt source mismatch')
    if old and rows[0]['date']<old['releases'][0]['date']:raise ValueError('older response')
    status=evaluate(rows)
    different=not old or old['releases']!=rows or old['devices']!=status
    print(PROJECTS[project],transport,rows[1]['tag'],'->',rows[0]['tag'],'first receipt' if not old else 'changed' if different else 'unchanged')
    for device,decision in status.items():
        origin=decision['now'] or decision['previous']
        print(device.ljust(15),decision['action'].ljust(18),', '.join(origin) or 'No asset with an explicit matching architecture.')
    waiting=[d for d,r in status.items() if r['action']!='package listed']
    print('Wait for explicit package labels: '+', '.join(waiting) if waiting else 'Exact candidates for all four. Ready for a manual check.')
    print('Open the maintainer page:', 'https://github.com/'+PROJECTS[project]+'/releases/tag/'+rows[0]['tag'])
    print('Manifest evidence only. Package availability does not establish compatibility.')
    if not different:return
    folder.mkdir(parents=True,exist_ok=True)
    receipt={'observed_utc':datetime.now(timezone.utc).isoformat(),'source':transport,'repo':PROJECTS[project],'releases':rows,'devices':status}
    with NamedTemporaryFile('w',encoding='utf8',dir=folder,delete=False) as f:
        f.write(dumps(receipt,indent=2));f.flush();os.fsync(f.fileno())
    os.replace(f.name,target)
if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('project',choices=PROJECTS)
    ap.add_argument('--transport',choices=['sprite','public'],default='sprite')
    ap.add_argument('--dir',type=Path,default=Path('receipts'))
    ap.add_argument('--watch',action='store_true',help='Refresh every six hours, only when explicitly enabled.')
    a=ap.parse_args()
    while True:
        try:report(a.project,a.transport,a.dir)
        except (HTTPError,URLError,OSError,ValueError,KeyError,TypeError,AttributeError,IndexError,subprocess.SubprocessError) as e:
            print('Review needed:',type(e).__name__,getattr(e,'code',''), 'No receipt replaced.',file=sys.stderr)
            if not a.watch:sys.exit(2)
        if not a.watch:break
        time.sleep(21600)
