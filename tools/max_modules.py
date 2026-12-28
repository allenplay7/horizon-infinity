"""Rebuild and verify Max's Infinity content modules without publishing them."""

import argparse
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    "infinity_core",
    "infinity_expedition",
    "infinity_expedition_core",
    "infinity_expedition_frontier",
    "infinity_expedition_harvest",
    "infinity_expedition_mechanical",
    "infinity_materials",
    "infinity_occultism_dusts",
    "infinity_power",
    "infinity_workshop",
    "infinity_workshop_capstone",
}
WORLD_REGISTRATIONS = "infinity_local_world_registrations"


def load_tool(path):
    return runpy.run_path(str(ROOT / path))


def build_modules(scratch, *, lootr_preview=False):
    original = load_tool("tools/core.py")["payload"]()
    yield load_tool("tools/ae2-harvest.py")["payload"](original)

    quests = load_tool("tools/quests.py")
    for path in quests["build_addons"](quests["load_catalog"](), scratch, lootr_preview=lootr_preview):
        yield path.read_bytes()

    for script, filename in (
        ("progression/build-harvest-quests.py", "harvest.hmod"),
        ("integrations/materials/build-workshop.py", "workshop.hmod"),
    ):
        path = scratch / filename
        load_tool(script)["build"](path)
        yield path.read_bytes()

    capstone = scratch / "inputs" / "capstone.hmod"
    capstone.parent.mkdir()
    load_tool("progression/endgame/build-capstone.py")["build"](capstone)
    for path in load_tool("tools/align-ores.py")["build_replacements"](scratch, capstone).values():
        yield path.read_bytes()

    recipes = load_tool("tools/stage-recipes.py")
    for source in recipes["SOURCES"]:
        yield recipes["package"](ROOT / "integrations" / source)


def build_art(payloads, art):
    """Embed the reviewed item art in its existing namespace-owning providers."""
    texture_pack = load_tool("integrations/textures/build-infinity-items.py")["prepare"]()
    providers = {}
    with ZipFile(BytesIO(texture_pack)) as textures:
        names = [name for name in textures.namelist() if name.startswith("assets/")]
        if len(names) != len(art["assets"]) or set(names) != art["assets"].keys():
            raise ValueError("Generated Infinity artwork has unexpected paths")
        for name, record in art["assets"].items():
            data = textures.read(name)
            provider = record["provider"]
            if (provider not in art["replace"] or not name.startswith(f"assets/{provider}/")
                    or sha256(data).hexdigest() != record["sha256"]):
                raise ValueError(f"Generated Infinity artwork does not match the pin for {name}")
            providers.setdefault(provider, {})[name] = data

    versions = {key: record["version"] for key, record in art["replace"].items()}
    for payload in payloads:
        with ZipFile(BytesIO(payload)) as original:
            manifest_name = "horizon-mod.toml"
            manifest_text = original.read(manifest_name).decode("utf-8")
            manifest = tomllib.loads(manifest_text)
            key = manifest["id"]
            if key not in versions:
                yield payload
                continue
            old = f'version = "{manifest["version"]}"'
            if manifest_text.count(old) != 1:
                raise ValueError(f"Ambiguous manifest version for {key}")
            manifest_text = manifest_text.replace(old, f'version = "{versions[key]}"', 1)
            for dependency, constraint in manifest.get("dependencies", {}).items():
                if dependency not in versions:
                    continue
                old = f'{dependency} = "{constraint}"'
                if (not isinstance(constraint, str) or not constraint.startswith("=")
                        or manifest_text.count(old) != 1):
                    raise ValueError(f"Unexpected art dependency {key} → {dependency}")
                manifest_text = manifest_text.replace(old, f'{dependency} = "={versions[dependency]}"', 1)

            replacements = dict(providers.get(key, {}))
            replacements[manifest_name] = manifest_text.encode("utf-8")
            stream = BytesIO()
            with ZipFile(stream, "w") as rebuilt:
                rebuilt.comment = original.comment
                for info in original.infolist():
                    data = (replacements.pop(info.filename) if info.filename in replacements
                            else original.read(info))
                    rebuilt.writestr(copy(info), data)
                for name, data in sorted(replacements.items()):
                    info = ZipInfo(name)
                    info.create_system = 0
                    rebuilt.writestr(info, data, compress_type=ZIP_DEFLATED)
        yield stream.getvalue()


def verify(world_packs=None, *, target="registered"):
    """Return the checked ID, version and SHA-256 records keyed by package ID."""
    if target not in ("registered", "loot", "art"):
        raise ValueError("Unknown Infinity module version")
    tab = load_tool("tools/max_tab.py")
    pins = tab["pins"](target)
    expected = MODULES | ({WORLD_REGISTRATIONS} if world_packs is not None else set())
    locked_compression = load_tool("tools/locked_compression.py")["locked_compression"]
    with locked_compression(), TemporaryDirectory(prefix="infinity-modules-") as scratch:
        payloads = list(build_modules(Path(scratch), lootr_preview=target in ("loot", "art")))
        if target == "art":
            payloads = list(build_art(payloads, tab["LOCK"]["art"]))
    if world_packs is not None:
        world = load_tool("tools/world-registrations.py")
        lock = json.loads((ROOT / "pack/world-packs.json").read_bytes())
        # The builder validates size, SHA-256, SHA-512 and pack format before extracting definitions.
        payload, _ = world["prepare_reviewed"](Path(world_packs), lock)
        payloads.append(payload)

    verified = {}
    for payload in payloads:
        with ZipFile(BytesIO(payload)) as archive:
            manifest = tomllib.loads(archive.read("horizon-mod.toml").decode("utf-8"))
        key = manifest["id"]
        if key not in expected or key in verified:
            raise ValueError(f"Unexpected or duplicate rebuilt package {key}")
        checksum = sha256(payload).hexdigest()
        pin = pins[key]
        if (pin["kind"] != "mod" or manifest["version"] != pin["version"]
                or checksum != pin["sha256"]):
            raise ValueError(f"Rebuilt package does not match the registered Max pin for {key}")
        verified[key] = {"version": manifest["version"], "sha256": checksum}
    if verified.keys() != expected:
        raise ValueError(f"Missing rebuilt packages: {', '.join(sorted(expected - verified.keys()))}")
    return dict(sorted(verified.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world-packs", type=Path,
                        help="Directory of the five locked local world ZIPs for verifying the companion")
    parser.add_argument("--target", choices=("registered", "loot", "art"), default="registered",
                        help="Use loot for the 119.7 Frontier and Lootr pair or art for the 119.8.1 embedded artwork")
    args = parser.parse_args()
    try:
        checked = verify(args.world_packs, target=args.target)
    except (OSError, ValueError, BadZipFile, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    for key, pin in checked.items():
        print(key, pin["version"], pin["sha256"])
    print(f"Verified {len(checked)} Infinity modules")


if __name__ == "__main__":
    main()
