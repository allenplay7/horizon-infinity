"""Build the registry-only edition of the expansion, without native trust."""
from pathlib import Path
import os, runpy, zipfile, tomllib
from concurrent.futures import ThreadPoolExecutor

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
base = runpy.run_path(str(TOOLS / "build-pack.py"))
expand = runpy.run_path(str(TOOLS / "expand.py"))
read = base["read"]
archive = ROOT / "dist/horizon-infinity-0.1.0-experimental.2.hpack"


def build():
    base["build"]()
    original = read("pack/pack.lock.json")
    extra = read("pack/expansion.lock.json")["mods"]
    registry = read("database/horizon-ports.json")
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    for key, pin in extra.items():
        if key in original or not any(all(v.get(k) == pin[k] for k in ("url", "sha256", "version"))
                                      for v in registry[key]["versions"]):
            raise ValueError(f"Duplicate or unknown registry release {key}")
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(base["inspect"], extra.items()))
    packages = [expand["inspect"](cache / pin["url"].split("/")[-1]) for pin in original.values()]
    additions = [expand["inspect"](cache / pin["file"], key, pin) for key, pin in extra.items()]
    expand["verify_side"](packages, additions)
    base["resolve"]({pkg.id: pkg.manifest for pkg in packages + additions})
    manifest = (ROOT / "pack/horizon-modpack.toml").read_text("utf8")
    manifest = manifest.replace("experimental.1", "experimental.2").replace(
        "horizon_infinity_experimental", "horizon_infinity_expanded").replace(
        "Infinity | Experimental", "Infinity | Expanded")
    for key, pin in sorted(extra.items()):
        manifest += f'\n[[mods]]\nid = "{key}"\nversion = "{pin["version"]}"\nsha256 = "{pin["sha256"]}"\n'
    lock = original | extra
    if {m["id"]: m["sha256"] for m in tomllib.loads(manifest)["mods"]} != {
            k: v["sha256"] for k, v in lock.items()}:
        raise ValueError("Expanded manifest differs from reviewed pins")
    with zipfile.ZipFile(archive, "w") as output:
        entry = zipfile.ZipInfo("horizon-modpack.toml")
        entry.create_system = 0
        output.writestr(entry, manifest.encode())
    digest = base["digest"](archive.read_bytes())
    archive.with_suffix(".hpack.sha256").write_bytes(f"{digest}  {archive.name}\n".encode())
    print(len(lock), "registry packages", digest)
    return lock


if __name__ == "__main__":
    build()
