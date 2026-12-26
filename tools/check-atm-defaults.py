"""Read-only comparison of an installed profile with verified ATM10 8.8 values."""
import argparse
import json
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def compare(profile, workshop=False):
    report = json.loads((ROOT / "database/atm-settings.json").read_bytes())
    native = json.loads((ROOT / "configs/atm10.json").read_bytes())["native"]
    flags = profile / "horizon-mods.txt"
    if flags.is_file():
        enabled = {line.strip() for line in flags.read_text(encoding="utf-8-sig").splitlines()}
    else:
        enabled = None
    for entry in report["supported_mappings"]:
        if not workshop and entry["mod"] in native:
            continue
        relative = entry["horizon_file"]
        mod_data = relative.startswith("horizon-mods/.horizon-mod-data/")
        if mod_data and enabled is not None and f"mod.{entry['mod']}:true" not in enabled:
            continue
        path = profile / relative if mod_data else profile / "config" / relative
        key = entry["horizon_key"]
        wanted = entry["value"]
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path, help="Outlands guest game directory")
    parser.add_argument("--workshop", action="store_true", help="Also check the five native settings")
    args = parser.parse_args()
    rows = list(compare(args.profile, args.workshop))
    for relative, key, wanted, status in rows:
        print(f"{relative}  {key}  ATM10={json.dumps(wanted)}  {status}")
    matched = sum(row[-1] == "match" for row in rows)
    print(f"{matched}/{len(rows)} verified settings match. No files changed.")
    raise SystemExit(int(matched != len(rows)))
