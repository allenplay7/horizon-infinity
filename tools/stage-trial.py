"""Prepare a shared source tree and two side-specific, linked runtime sets. No compilation."""
import argparse
import os
from pathlib import Path
import runpy
import shutil
import tempfile
import tomllib

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent


def tool(name):
    return runpy.run_path(str(TOOLS / (name + ".py")))


installer = tool("install-native")
expand = tool("expand")
read = installer["BUILD"]["read"]


def prepare(root, sources, runtime, *, share=False, outlands=False):
    packages = [expand["inspect"](path) for path in runtime]
    native = [expand["Package"](manifest.parent, tomllib.loads(manifest.read_text("utf8")), {}, [])
              for manifest in sources.glob("*/horizon-mod.toml")]
    expected = read("pack/native.lock.json") | {
        k: p for k, p in read("pack/next-trials.json")["candidates"].items() if p["kind"] == "native"}
    if {pkg.id: pkg.manifest["version"] for pkg in native} != {k: p["version"] for k, p in expected.items()}:
        raise ValueError("Unexpected native sources")
    for side, excluded in (("client", "server"), ("server", "client")):
        selected = [p for p in packages if p.manifest["side"] != excluded]
        # build-expanded already checks the base. Compare new packages against it,
        # without treating existing selectable stonecutter outputs as additions.
        base_ids = read("pack/pack.lock.json")
        base = [p for p in selected if p.id in base_ids]
        additions = [p for p in selected if p.id not in base_ids]
        expand["verify_side"](native + base, additions)
        home = root / side
        dest = home / "horizon-mods"
        dest.mkdir(parents=True)
        for package in selected:
            target = dest / package.path.name
            shared = root / "client/horizon-mods" / target.name
            if side == "server" and shared.is_file():
                target.hardlink_to(shared)
            else:
                if share:
                    target.hardlink_to(package.path)
                else:
                    shutil.copyfile(package.path, target)
        ids = {p.id for p in selected}
        (home / "horizon-mods.txt").write_text(installer["flags"](ids), "utf8")
        if outlands:
            installer["CONFIG"]["seed_workshop_menril"](home)
            if side == "client":
                installer["CONFIG"]["seed_outlands"](home)
        installer["configuration"](home, ids, side)
        if "autopickup" in ids:
            installer["CONFIG"]["seed_expansion"](home)
        print(side, len(ids), "runtime files plus", len(native), "native projects")


def stage(destination, archives=None, *, share=False, outlands=False):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Reuse the existing stage or supply an unused path")
    destination.parent.mkdir(exist_ok=True, parents=True)
    pins = tool("build-expanded")["build"]()
    cache = Path(os.getenv("INFINITY_CACHE", ROOT / ".cache"))
    paths = [cache / p["url"].split("/")[-1] for p in pins.values()]
    paths.extend(p[0] for p in installer["content_packages"]().values())
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        scratch = Path(temp)
        folder = scratch / "profile"
        source = folder / "native-source"
        installer["NATIVE"]["stage"](source, archives)
        tool("trial-sources")["stage"](source, archives)
        tool("field-trial")["stage"](scratch / "field")
        paths.extend(sorted((scratch / "field").glob("*.hmod")))
        prepare(folder, source, paths, share=share, outlands=outlands)
        folder.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--native-archives", type=Path)
    args = parser.parse_args()
    stage(args.destination, args.native_archives)
