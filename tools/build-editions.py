"""Build and verify the two larger Horizon registry editions without editing Stable."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import tomllib
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
BUILD = runpy.run_path(str(ROOT / "tools/build-registry.py"))
LOCK = ROOT / "registry/editions.json"


def editions():
    base, data = BUILD["archive"]()
    yield base, data
    lock = json.loads(LOCK.read_bytes())
    if lock["baseline_sha256"] != hashlib.sha256(data).hexdigest():
        raise ValueError("Review the new baseline before updating Plus and Max")
    source = (ROOT / "registry/horizon-modpack.toml").read_text(encoding="utf8")
    license_text = source.split("format = ", 1)[0]
    pins = {pin["id"]: pin for pin in base["mods"]}
    for tier in ("plus", "max"):
        row = lock[tier]
        for key, pin in row["add"].items():
            if key in pins or set(pin) != {"version", "sha256"}:
                raise ValueError(f"Duplicate or incomplete pin for {key}")
            pins[key] = {"id": key, **pin}
        header = dict(format=1, id="horizon_infinity_" + tier, name="Horizon Infinity: " + tier.title(),
                      version=row["version"], game=base["game"], authors=base["authors"],
                      description=row["description"])

        def lines(fields):
            return "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in fields.items())

        manifest = license_text + lines(header)
        for key in sorted(pins):
            manifest += "\n[[mods]]\n" + lines(pins[key])
        pack = tomllib.loads(manifest)
        if pack["format"] != 1 or pack["id"] != "horizon_infinity_" + tier:
            raise ValueError("Unexpected edition identity")
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.]+)?", pack["version"]):
            raise ValueError("Invalid edition version")
        for pin in pack["mods"]:
            if (not re.fullmatch(r"[a-z0-9_]{1,64}", pin["id"]) or not pin["version"]
                    or not re.fullmatch(r"[0-9a-f]{64}", pin["sha256"])):
                raise ValueError(f"Invalid pin for {pin['id']}")
        output = BytesIO()
        with ZipFile(BytesIO(data)) as template, ZipFile(output, "w") as archive:
            for name in sorted(template.namelist()):
                info = ZipInfo(name)
                info.create_system = 0
                archive.writestr(info, manifest.encode() if name == BUILD["MANIFEST"] else template.read(name))
        yield pack, output.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--index", type=Path, help="Check all exact pins against a Horizon registry index")
    parser.add_argument("--require-listed", action="store_true")
    args = parser.parse_args()
    if args.require_listed and not args.index:
        parser.error("--require-listed needs --index")
    index = json.loads(args.index.read_bytes()) if args.index else None
    if index is not None and index.get("schema") != 1:
        raise ValueError("Unrecognized Horizon registry")
    for pack, data in editions():
        name = f"{pack['id']}-{pack['version']}.hpack"
        digest = hashlib.sha256(data).hexdigest()
        if index is not None:
            BUILD["verify_index"](pack, index)
            if not BUILD["listed_version"](pack, data, index) and args.require_listed:
                raise ValueError(f"{name} is not listed yet")
        for file, payload in [(name, data), (name + ".sha256", f"{digest}  {name}\n".encode())]:
            path = ROOT / "dist" / file
            if args.check or pack["id"] == "horizon_infinity":
                if path.read_bytes() != payload:
                    raise ValueError(f"Rebuild {file}")
            else:
                path.write_bytes(payload)
        print(name, len(pack["mods"]), digest)


if __name__ == "__main__":
    main()
