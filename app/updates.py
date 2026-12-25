"""Manual, read-only check of published tags, including release candidates."""
import json,re
from pathlib import Path
from urllib.request import Request,urlopen

def version(tag):
    m=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-rc(\d+))?',tag)
    if m:
        major,minor,patch,rc=m.groups()
        return int(major),int(minor),int(patch),rc is None,int(rc or 0)

def compare(data,local):
    tags=[r.get('tag_name','') for r in data if not r.get('draft')]
    versions=[(version(tag),tag) for tag in tags if version(tag)]
    if not versions:return 'No published release'
    latest,tag=max(versions)
    return ('Update available  •  ' if latest>version(local) else 'No newer release  •  GitHub  ') +tag

def check():
    from xml.etree import ElementTree
    repo='https://github.com/Irzox24/boring-notch-kali/releases'
    req=Request(repo+'.atom',headers={'User-Agent':'Boring-Notch-Kali'})
    with urlopen(req,timeout=5) as response:
        feed=ElementTree.fromstring(response.read(1024*1024))
    releases=[]
    for link in feed.findall('{*}entry/{*}link'):
        url=link.get('href','')
        if url.startswith(repo+'/tag/'):
            releases.append({'tag_name':url.removeprefix(repo+'/tag/')})
    return compare(releases,json.loads(Path(__file__).with_name('version.json').read_text())['version'])
