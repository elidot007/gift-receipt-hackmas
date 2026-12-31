"""Cross-check label selection without relying on the program's regular expressions."""
from pathlib import Path
from argparse import ArgumentParser
from datetime import datetime
import json
if not __debug__:
    raise RuntimeError('Verification requires assertions')
parser=ArgumentParser(description=__doc__)
parser.add_argument('folder',type=Path)
parser.add_argument('--transport',choices=('public','sprite'),default='public')
opts=parser.parse_args()
for p,repo in [('terminal','cli/cli'),('editor','zed-industries/zed')]:
    r=json.loads((opts.folder/(p+'-'+opts.transport+'.json')).read_text())
    assert r['source']==opts.transport and r['repo']==repo
    new,old=r['releases']
    assert datetime.fromisoformat(r['observed_utc'])>=datetime.fromisoformat(new['date'])>datetime.fromisoformat(old['date'])
    v=new['tag'].lstrip('v')
    if p=='terminal':
        expected=[[f'gh_{v}_windows_amd64.msi',f'gh_{v}_windows_amd64.zip'],[f'gh_{v}_macOS_amd64.zip'],[f'gh_{v}_macOS_arm64.zip'],[f'gh_{v}_linux_amd64.tar.gz']]
    else:
        expected=[['Zed-x86_64.exe'],['Zed-x86_64.dmg'],['Zed-aarch64.dmg'],['zed-linux-x86_64.tar.gz']]
    for label,files in zip(('Windows x64','Intel Mac','Apple silicon','Linux x64'),expected):
        assert r['devices'][label]['action']=='package listed',label
        assert r['devices'][label]['now']==files and set(files)<=set(new['files']),label
    print(opts.transport,p,'verified four targets',new['tag'])
