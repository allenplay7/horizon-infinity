"""Build the small Windows launcher helper from an explicit list of public files."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import runpy
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
INSTALL = runpy.run_path(str(ROOT / "tools/install-registry.py"))
OUTPUT = ROOT / "dist/Horizon-Infinity-RC4-Windows.zip"
BUTTON = "Install Outlands RC4.cmd"


def build():
    pack, data = INSTALL["release"]()
    files = ["LICENSE", BUTTON, "registry/horizon-modpack.toml", "registry/settings.json",
             "tests/registry-rc4.json", "tools/build-registry.py", "tools/install-registry.py"]
    buf = BytesIO()
    with ZipFile(buf, "w") as out:
        def write(name, payload):
            info = ZipInfo("Horizon Infinity RC4/" + name)
            info.create_system = 0
            out.writestr(info, payload)

        for name in files:
            content = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
            if name == BUTTON:
                content = content.replace(b"\n", b"\r\n")
            write(name, content)
        write(f"dist/{pack['id']}-{pack['version']}.hpack", data)
    return buf.getvalue()


if __name__ == "__main__":
    payload = build()
    OUTPUT.write_bytes(payload)
    print(sha256(payload).hexdigest(), OUTPUT.name)
