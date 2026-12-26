"""Reconstruct a locked, local WASM patch without modifying existing profile hard links."""
from hashlib import sha256
from pathlib import Path
import tempfile


def materialize(cache, stock_pin, pin, delta_path, apply_delta, label):
    key = pin["id"]
    source = pin["source"]
    if source != {"file": stock_pin["url"].split("/")[-1],
                  "version": stock_pin["version"], "sha256": stock_pin["sha256"]}:
        raise ValueError(f"Unsupported stock {label} release")
    original = cache / source["file"]
    if original.name != source["file"] or original.parent != cache:
        raise ValueError(f"Invalid {label} input path")
    if original.is_symlink() or not original.is_file():
        raise ValueError(f"Expected the stock {label} archive in the registry cache")
    stock = original.read_bytes()
    delta = delta_path.read_bytes()
    if sha256(stock).hexdigest() != source["sha256"] or sha256(delta).hexdigest() != pin["delta_sha256"]:
        raise ValueError(f"{label} input or patch checksum mismatch")
    target = cache / pin["file"]
    if pin["file"] != f'{key}-{pin["version"]}.hmod' or target.name != pin["file"] or target == original:
        raise ValueError(f"Invalid {label} output path")
    if target.is_symlink():
        raise ValueError(f"Refusing redirected {label} output")
    if not target.exists() or sha256(target.read_bytes()).hexdigest() != pin["sha256"]:
        data = apply_delta(stock, delta)
        if len(data) != pin["size"] or sha256(data).hexdigest() != pin["sha256"]:
            raise ValueError(f"Rebuilt {label} differs from tested bytes")
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            staged = Path(temp) / target.name
            staged.write_bytes(data)
            staged.replace(target)
    return target
