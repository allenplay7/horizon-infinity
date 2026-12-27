"""Build the client-only low-durability warning from the pinned registry archive."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import tomllib
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
WEAR = ROOT / "integrations/wear"
OPTIONS = runpy.run_path(str(ROOT / "tools/outlands-options.py"))
STOCK = json.loads((ROOT / "pack/outlands.json").read_bytes())["packages"]["durabilityviewer"]


def payload(original: bytes) -> bytes:
    pin = OPTIONS["tool_wear_pin"](ROOT, STOCK)
    if sha256(original).hexdigest() != pin["source"]["sha256"]:
        raise ValueError("Unexpected Durability Viewer input")
    delta = (WEAR / "wear.delta").read_bytes()
    if (sha256(delta).hexdigest() != pin["delta_sha256"]
            or sha256((WEAR / "wear.patch").read_bytes()).hexdigest() != pin["patch_sha256"]):
        raise ValueError("Unexpected Durability Viewer patch")
    tool = runpy.run_path(str(ROOT / "integrations/wasm/delta.py"))
    result = tool["apply_delta"](original, delta)
    if sha256(result).hexdigest() != pin["sha256"]:
        raise ValueError("Unexpected Durability Viewer output")
    with ZipFile(BytesIO(result)) as archive:
        manifest = tomllib.loads(archive.read("horizon-mod.toml").decode())
        if (manifest["id"] != pin["id"] or manifest["version"] != pin["version"]
                or manifest["side"] != "client" or manifest["license"] != "MIT"
                or archive.read("LICENSE") != (WEAR / "LICENSE").read_bytes()
                or sha256(archive.read("src/lib.rs")).hexdigest() != pin["lib_sha256"]):
            raise ValueError("Unexpected Durability Viewer source or manifest")
    return result


if __name__ == "__main__":
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    data = payload((cache / STOCK["file"]).read_bytes())
    print(STOCK["file"], sha256(data).hexdigest())
