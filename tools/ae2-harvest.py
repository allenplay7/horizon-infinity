"""Rebuild the local Infinity Core archive with the four missing AE2 pickaxe entries."""

from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile, ZipInfo


KEY = "infinity_core"
FILE = "infinity_core-0.1.0.hmod"
ORIGINAL = "4d649eba99eb5d3a62c9f5ebcb9844892bacd41552a5eaacc47f67a7fdb4105d"
SHA256 = "474eedeae9fed0114cc3ec7bef07c603955d999df34df669848124f30cab405d"
TAG = "data/minecraft/tags/block/mineable/pickaxe.json"
BLOCKS = ("ae2:charger", "ae2:crank", "ae2:growth_accelerator", "ae2:not_so_mysterious_cube")


def payload(original: bytes) -> bytes:
    """Preserve the original recipes and assets. Keep the registry release immutable."""
    digest = sha256(original).hexdigest()
    if digest == SHA256:
        return original
    if digest != ORIGINAL:
        raise ValueError("Expected the reviewed Infinity Core archive")
    output = BytesIO()
    tag = (json.dumps({"replace": False, "values": BLOCKS}, indent=2) + "\n").encode()
    with ZipFile(BytesIO(original)) as old, ZipFile(output, "w") as archive:
        for name in sorted(old.namelist() + [TAG]):
            data = tag if name == TAG else old.read(name)
            if name == "horizon-mod.toml":
                data = data.replace(b'version = "0.1.0"', b'version = "0.1.0+infinity.1"')
            # Stored members make the result independent of the local zlib version.
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, data)
    result = output.getvalue()
    if sha256(result).hexdigest() != SHA256:
        raise ValueError("Rebuilt Infinity Core failed pickaxe repair verification")
    return result
