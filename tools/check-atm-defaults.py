"""Read-only comparison of an installed profile with verified ATM10 8.8 values."""
import argparse
import json
from pathlib import Path
import runpy
import tomllib

ROOT = Path(__file__).resolve().parents[1]
CLIENT_ONLY = {"jei_horizon", "ench_desc"}
SERVER_ONLY = {"ironfurnaces_foundry", "mekanism"}


def active_server_config(profile):
    path = profile / "server.toml"
    if not path.is_file():
        return None
    section = tomllib.loads(path.read_text("utf-8-sig")).get("world", {})
    if not isinstance(section, dict):
        raise ValueError("Invalid world section in server.toml")
    world = section.get("name")
    if world is None:
        return None
    if not isinstance(world, str) or not world or world in (".", "..") or any(c in world for c in "/\\:"):
        raise ValueError("Invalid world name in server.toml")
    return profile / world / "serverconfig"


def upgrade_row(profile, server):
    """Include the optional field only when the installed source supports it."""
    home = profile.absolute()
    root = home.parent if server else home / "Workshop"
    receipt = root / "combined.json"
    if not receipt.is_file():
        return None
    rules = runpy.run_path(str(ROOT / "tools/workshop-mekanism.py"))
    digest = json.loads(receipt.read_bytes())["native_sources"][rules["MOD"]]
    if digest == rules["STOCK"]:
        return None
    if digest != rules["CANDIDATE"]:
        raise ValueError("Unrecognized Workshop Mekanism source")
    rules["verify_source"](root / "native-source" / rules["MOD"])
    effective = rules["resolve_config"](home, server=server)
    path = effective.path.relative_to(home).as_posix() if effective.path else "port default"
    status = "match" if effective.multiplier == rules["ATM10"] else "different"
    return path, rules["KEY"], rules["ATM10"], status


def compare(profile, workshop=False, *, server=False, include_skipped=False):
    report = json.loads((ROOT / "database/atm-settings.json").read_bytes())
    native = json.loads((ROOT / "configs/atm10.json").read_bytes())["native"]
    flags = profile / "horizon-mods.txt"
    enabled = None
    if not server and flags.is_file():
        enabled = set()
        for line in flags.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition(":")
            if value.strip() == "true" and key.strip().startswith("mod."):
                enabled.add(key.strip().removeprefix("mod."))
    override = active_server_config(profile) if server and workshop else None
    for entry in report["supported_mappings"]:
        if not workshop and entry["mod"] in native:
            continue
        relative = entry["horizon_file"]
        mod_data = relative.startswith("horizon-mods/.horizon-mod-data/")
        key = entry["horizon_key"]
        wanted = entry["value"]
        if server and entry["mod"] in CLIENT_ONLY:
            if include_skipped:
                yield relative, key, wanted, "skipped (client only)"
            continue
        if mod_data and enabled is not None and entry["mod"] not in enabled:
            if include_skipped:
                yield relative, key, wanted, "skipped (stock client viewer not enabled)"
            continue
        path = profile / relative if mod_data else profile / "config" / relative
        if override is not None and entry["mod"] in SERVER_ONLY:
            candidate = override / relative
            if candidate.exists() or candidate.is_symlink():
                path = candidate
                relative = candidate.relative_to(profile).as_posix()
        try:
            raw = path.read_text("utf-8-sig")
            if mod_data:
                current = int(raw.strip())
            elif path.suffix == ".txt":
                current = raw.strip()
            else:
                current = json.loads(raw) if path.suffix == ".json" else tomllib.loads(raw)
                for part in key.split("."):
                    current = current[part]
            status = "match" if type(current) is type(wanted) and current == wanted else "different"
        except FileNotFoundError:
            status = "missing file"
        except (ValueError, KeyError, TypeError, OSError):
            status = "unreadable file or missing field"
        yield (relative, key, wanted, status)
    if workshop:
        extra = upgrade_row(profile, server)
        if extra:
            yield extra


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path, help="Outlands client or dedicated server directory")
    parser.add_argument("--workshop", action="store_true", help="Also check Workshop native settings, including the optional Mekanism port")
    parser.add_argument("--server", action="store_true", help="Check dedicated server settings and skip client-only settings")
    args = parser.parse_args(argv)
    try:
        rows = list(compare(args.profile, args.workshop, server=args.server, include_skipped=True))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Could not check ATM10 settings: {error}\n")
    for relative, key, wanted, status in rows:
        print(f"{relative}  {key}  ATM10={json.dumps(wanted)}  {status}")
    matched = sum(row[-1] == "match" for row in rows)
    skipped = sum(row[-1].startswith("skipped") for row in rows)
    checked = len(rows) - skipped
    print(f"{matched}/{checked} verified settings match. {skipped} skipped. No files changed.")
    return int(checked == 0 or matched != checked)


if __name__ == "__main__":
    raise SystemExit(main())
