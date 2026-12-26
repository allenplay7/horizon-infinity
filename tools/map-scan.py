"""Verify the reviewed Chunk Map integration for full Outlands."""
import json
import os
from pathlib import Path
import runpy


ROOT = Path(__file__).resolve().parents[1]
KEY = "chunkmap"


def verify(cache, stock_pin):
    shared = runpy.run_path(str(ROOT / "integrations/wasm/verify-shared.py"))
    return shared["verify"](cache, stock_pin, KEY, "Chunk Map", "map-scan.json",
                            "map", {"src/client.rs": "client_sha256"})


if __name__ == "__main__":
    pin = json.loads((ROOT / "pack/pack.lock.json").read_bytes())[KEY]
    archive, digest = verify(Path(os.getenv("INFINITY_CACHE", ROOT / ".cache")), pin)
    print(archive.name, digest)
