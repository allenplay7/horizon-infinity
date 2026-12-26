import json,tomllib,re,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'configs'
def apply(profile):
    for i,r in json.loads((root/'settings.json').read_bytes()).items():
        if not r['file']:continue
        dest=profile/'config'/r['file']
        if dest.exists():continue
        text=(root/'defaults'/r['file']).read_text('utf8')
        for k,n in r['recommended'].items():
            lo,hi=r['valid'][k]
            if type(n)!=int or not lo<=n<=hi:raise ValueError(k)
            text=re.sub('^'+re.escape(k)+r' = .*$',f'{k} = {n}',text,flags=re.M)
            assert tomllib.loads(text)[k]==n
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('x',encoding='utf8') as f:f.write(text)
if __name__=='__main__':apply(Path(sys.argv[1]))
