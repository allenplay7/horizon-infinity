"""Download verified preview sources into an empty staging area. Does not compile or grant trust."""
import argparse, hashlib, json, stat, subprocess, tempfile, tomllib, zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse,unquote
from contextlib import ExitStack

ROOT=Path(__file__).resolve().parents[1]
def verify(bundle, expected):
    if hashlib.sha256(bundle.read_bytes()).hexdigest()!=expected['sha256']:
        raise ValueError(f'Hash mismatch: {bundle.name}')

def unpack(z,target,mod,lock):
    seen=set()
    if sum(i.file_size for i in z.infolist())>512*1024**2:raise ValueError('Oversized source bundle')
    for info in z.infolist():
        parts=info.filename.rstrip('/').split('/')
        if (any(s in ('','.','..') or s.rstrip('. ')!=s or ':' in s or '\\' in s for s in parts)
            or stat.S_ISLNK(info.external_attr>>16)
            or info.filename.casefold() in seen):
            raise ValueError('Invalid source path '+info.filename)
        seen.add(info.filename.casefold())
    m=tomllib.loads(z.read('horizon-mod.toml').decode())
    c=tomllib.loads(z.read('Cargo.toml').decode())
    if not (m['id']==mod and m['api']=='0.2' and m['native']['game']=='26.4.1'
            and m['version']==lock['version']==c['package']['version']
            and c['package']['license']==lock['license']
            and m['native']['horizon']==lock['native']):
        raise ValueError('Metadata mismatch: '+mod)
    z.extractall(target/mod)
    return m['native']['mixins']

def stage(dest,archives=None):
    pins=json.loads((ROOT/'pack/native.lock.json').read_bytes())
    if dest.exists():raise FileExistsError('Choose a new directory')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        target=Path(tmp)/'src'
        revisions=set()
        for mod,v in pins.items():
            url=urlparse(v['url'])
            if url.scheme!='https' or url.netloc!='github.com' or not url.path.startswith('/allenplay7/'):
                raise ValueError(mod)
            name=PurePosixPath(unquote(url.path)).name
            bundle=(archives or Path(tmp))/name
            if not archives:
                subprocess.run(['curl','--proto','=https','--proto-redir','=https','-fsSL','--retry','3',v['url'],'-o',str(bundle)],check=True)
            verify(bundle,v)
            with zipfile.ZipFile(bundle) as z:revisions.add((v['native'],unpack(z,target,mod,v)))
        if len(revisions)!=1:raise ValueError('Mismatched native revisions')
        target.rename(dest)
    print(len(pins),'verified native projects staged for review at',dest)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--archives',type=Path)
    a=parser.parse_args()
    stage(a.destination,a.archives)
