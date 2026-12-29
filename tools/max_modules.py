"""Rebuild and verify Max's Infinity content modules without publishing them."""

import argparse
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from os.path import lexists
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


def build_modules(scratch, *, lootr_preview=False, nightly=False):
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
        builder = load_tool(script)["build"]
        if filename == "harvest.hmod":
            builder(path, nightly=nightly)
        else:
            builder(path)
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


CAPSTONE = "infinity_workshop_capstone"
VALOR_MEMBER = f"data/{CAPSTONE}/recipe_filter/valor_core.json"


def with_valor(payload):
    """Keep Vast Star unchanged and repair only its existing Valor Core recipe."""
    with ZipFile(BytesIO(payload)) as archive:
        name = "horizon-mod.toml"
        text = archive.read(name).decode()
        manifest = tomllib.loads(text)
        if manifest["id"] != CAPSTONE:
            return payload
        old = 'version = "0.1.0+infinity.art.1"'
        if (text.count(old) != 1 or "vaststar" in manifest["dependencies"]
                or VALOR_MEMBER in archive.namelist()):
            raise ValueError("Unexpected Capstone baseline")
        text = text.replace(old, 'version = "0.1.0+infinity.valor.1"')
        text = text.rstrip() + '\nvaststar = "=0.1.1"\n'
        updated = tomllib.loads(text)
        if updated["dependencies"] != manifest["dependencies"] | {"vaststar": "=0.1.1"}:
            raise ValueError("Unexpected Capstone dependency change")
        stream = BytesIO()
        with ZipFile(stream, "w") as result:
            for entry in archive.infolist():
                data = text.encode() if entry.filename == name else archive.read(entry)
                result.writestr(copy(entry), data)
            info = ZipInfo(VALOR_MEMBER)
            info.create_system = 0
            data = (ROOT / "integrations/recipes/valor_core.json").read_bytes()
            result.writestr(info, data)
    return stream.getvalue()


def retag_module(payload, pins, *, process=False):
    """Update a module release and the exact requirements that changed with it.

    Keep all third-party references, including the four original download
    versions in [[jar]], verbatim. Only normalize our own dependency ranges.
    """
    with ZipFile(BytesIO(payload)) as original:
        member = "horizon-mod.toml"
        text = original.read(member).decode("utf-8")
        manifest = tomllib.loads(text)
        key = manifest["id"]
        if key not in MODULES | {WORLD_REGISTRATIONS}:
            raise ValueError(f"Not an Infinity module: {key}")
        version = pins[key]["version"]
        if manifest["version"] == version:
            return payload
        changes = {"version": ("version", manifest["version"], version)}
        for provider, rule in manifest.get("dependencies", {}).items():
            if process and provider == "mekanism":
                if rule != "=0.4.0+hz.0342a42":
                    raise ValueError(f"Unexpected Mekanism dependency for {key}")
                changes[provider] = ("mekanism_process", rule, "=" + pins["mekanism_process"]["version"])
            elif provider in MODULES | {"lootr", "ironfurnaces_foundry"} and rule.startswith("="):
                changes[provider] = (provider, rule, "=" + pins[provider]["version"])
        for field, (replacement, old, new) in changes.items():
            source = f'{field} = "{old}"'
            if text.splitlines().count(source) != 1 or text.count(source) != 1:
                raise ValueError(f"Ambiguous release field {field} in {key}")
            text = text.replace(source, f'{replacement} = "{new}"')
        stream = BytesIO()
        with ZipFile(stream, "w") as rebuilt:
            rebuilt.comment = original.comment
            for info in original.infolist():
                data = text.encode() if info.filename == member else original.read(info)
                rebuilt.writestr(copy(info), data)
        return stream.getvalue()


TAB = load_tool("tools/max_tab.py")
REFERENCE_TARGETS = ("unified", *TAB["NIGHTLY_TARGETS"])
TARGETS = ("registered", "loot", "art", *REFERENCE_TARGETS)


def export_modules(output, modules):
    """Write all archives beside the new destination before publishing it."""
    if lexists(output):
        raise FileExistsError(f"Module output already exists: {output}")
    with TemporaryDirectory(dir=output.parent, prefix=".max-") as directory:
        staging = Path(directory)
        for key, payload in modules:
            (staging / (key + ".hmod")).write_bytes(payload)
        if lexists(output):
            raise FileExistsError(f"Module output already exists: {output}")
        staging.rename(output)


def verify(world_packs=None, *, target="registered", output=None, world_module=None):
    """Return the checked ID, version and SHA-256 records keyed by package ID."""
    if target not in TARGETS:
        raise ValueError("Unknown Infinity module version")
    if (target == "world-gems") != (world_module is not None):
        raise ValueError("Only world-gems requires and accepts --world-module")
    tab = TAB
    pins = tab["pins"](target)
    references = target in REFERENCE_TARGETS
    if references and world_packs is not None:
        raise ValueError("This target uses reference metadata and cannot embed world ZIP data")
    expected = MODULES | ({WORLD_REGISTRATIONS} if references or world_packs is not None else set())
    locked_compression = load_tool("tools/locked_compression.py")["locked_compression"]
    with locked_compression(), TemporaryDirectory(prefix="infinity-modules-") as scratch:
        payloads = list(build_modules(Path(scratch), lootr_preview=target != "registered",
                                      nightly=target in tab["NIGHTLY_TARGETS"]))
        if target == "art" or references:
            payloads = list(build_art(payloads, tab["LOCK"]["art"]))
        if target in tab["VALOR_TARGETS"]:
            payloads = [with_valor(raw) for raw in payloads]
    if references and world_module is None:
        payloads.append(load_tool("tools/max_references.py")["build_references"]())
    if target in tab["INTAKE_TARGETS"]:
        with locked_compression():
            intake = tab["pins"]("intake")
            payloads = [retag_module(raw, intake) for raw in payloads]
            if target == "process":
                payloads = [retag_module(raw, pins, process=True) for raw in payloads]
    if world_module is not None:
        # The compiled WASM provider is verified, never rebuilt from the older data-only manifest.
        provider = load_tool("tools/max_references.py")
        raw = Path(world_module).read_bytes()
        if sha256(raw).hexdigest() != provider["GEM_PROVIDER"]:
            raise ValueError("Unreviewed World Registrations module")
        with ZipFile(BytesIO(raw)) as archive:
            provider["gem_features"](archive, tomllib.loads(archive.read("horizon-mod.toml").decode()))
        payloads.append(raw)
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
    if output is not None:
        if not references:
            raise ValueError("Only the reference-based targets support local module export")
        export_modules(output, zip(verified, payloads, strict=True))
    return dict(sorted(verified.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--world-module", type=Path, help="Reviewed World Registrations 0.1.2 hmod for world-gems")
    parser.add_argument("--world-packs", type=Path,
                        help="Directory of the five locked local world ZIPs for verifying the companion")
    parser.add_argument("--target", choices=TARGETS, default="registered",
                        help="Use world-gems for 119.8.12.gems.2, official-five for 119.8.12")
    parser.add_argument("--output", type=Path,
                        help="New directory for the 12 verified local modules in a reference-based target")
    args = parser.parse_args()
    try:
        checked = verify(args.world_packs, target=args.target, output=args.output, world_module=args.world_module)
    except (OSError, ValueError, BadZipFile, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    for key, pin in checked.items():
        print(key, pin["version"], pin["sha256"])
    print(f"Verified {len(checked)} Infinity modules")


if __name__ == "__main__":
    main()
