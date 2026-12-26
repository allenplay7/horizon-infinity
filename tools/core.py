"""Package the original content integration separately until registry review."""
from pathlib import Path
import json,zipfile
root=Path(__file__).resolve().parents[1]
src=root/'mods/infinity-core'
out=root/'dist/infinity_core-0.1.0.hmod'
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out,'w') as z:
    for path in sorted(src.rglob('*')):
        if path.is_file():
            if path.suffix=='.json':json.loads(path.read_bytes())
            info=zipfile.ZipInfo(path.relative_to(src).as_posix())
            info.create_system=0
            z.writestr(info,path.read_bytes().replace(b'\r\n',b'\n'))
