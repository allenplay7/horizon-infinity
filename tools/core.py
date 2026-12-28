"""Package the original content integration separately until registry review."""
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def payload():
    source = ROOT / "mods/infinity-core"
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for path in sorted(source.rglob("*")):
            if path.is_file():
                data = path.read_bytes()
                if path.suffix == ".json":
                    json.loads(data)
                entry = ZipInfo(path.relative_to(source).as_posix())
                entry.create_system = 0
                archive.writestr(entry, data.replace(b"\r\n", b"\n"))
    return output.getvalue()


if __name__ == "__main__":
    out = ROOT / "dist/infinity_core-0.1.0.hmod"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(payload())
