import argparse
import copy
import json,tomllib,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'configs'


def seed_missing(destination, text):
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with destination.open('x', encoding='utf8') as file:
            file.write(text)
    except FileExistsError:
        pass


def native_defaults():
    settings = json.loads((root / "trial-settings.json").read_bytes())
    for mod, overrides in json.loads((root / "atm10.json").read_bytes())["native"].items():
        record, = settings[mod]["settings"]
        original = record["defaults"]
        result = copy.deepcopy(original)
        for key, value in overrides.items():
            *parts, field = key.split(".")
            current = result
            for part in parts:
                current = current[part]
            if type(current[field]) != type(value):
                raise ValueError(f"Wrong setting type for {mod}.{key}")
            current[field] = value
        yield Path(record["file"]), original, result


def seed_native(profile):
    for relative, _, defaults in native_defaults():
        seed_missing(profile / "config" / relative, json.dumps(defaults, indent=2) + "\n")


def seed_workshop_menril(profile):
    """Group Menril logs in new Workshop with Outlands profiles."""
    rule = json.loads((root / "settings.json").read_bytes())["gearbox_veinminer"]
    template = default_text(rule)
    tags = tomllib.loads(template)["group_tags"]
    menril = "integrateddynamics:menril_logs"
    if menril not in tags:
        tags.append(menril)
    # The pinned reader parses a single line of quoted tag IDs.
    text, count = re.subn(r"^group_tags = .*$", f"group_tags = {json.dumps(tags)}", template, flags=re.M)
    if count != 1:
        raise ValueError("Expected one Vein Miner group_tags line")
    seed_missing(profile / "config" / rule["file"], text)


def seed_outlands_hud(profile):
    flags = profile / "horizon-mods.txt"
    if not flags.is_file():
        return
    enabled = {line.strip() for line in flags.read_text(encoding="utf-8-sig").splitlines()}
    hud = json.loads((root / "outlands-hud.json").read_bytes())
    if "mod.blockmeter:true" in enabled and "mod.chunkmap:true" in enabled:
        binding = hud["blockmeter"]["toggle"]
        if binding != "key.keyboard.j":
            raise ValueError("Review Block Meter key")
        options = profile / "options.txt"
        vanilla = options.read_text(encoding="utf-8-sig").splitlines() if options.is_file() else []
        if not any(line.startswith("key.blockmeter.toggle:") or
                   (line.startswith("key") and binding in line) for line in [*enabled, *vanilla]):
            with flags.open("ab") as stream:
                if not flags.read_bytes().endswith(b"\n"):
                    stream.write(b"\n")
                stream.write(f"key.blockmeter.toggle:{binding}\n".encode())
    if "mod.betterpingdisplay:true" in enabled:
        filename = "betterpingdisplay-client.toml"
        defaults = (root / "defaults" / filename).read_text(encoding="utf8")
        fmt = hud["betterpingdisplay"]["textFormatString"]
        defaults = defaults.replace('textFormatString = "%dms"', 'textFormatString = ' + json.dumps(fmt))
        if fmt != "%d" or tomllib.loads(defaults)["textFormatString"] != fmt:
            raise ValueError("Review ping label format")
        seed_missing(profile / "config" / filename, defaults)
    if "mod.chunkmap:true" in enabled:
        filename = "chunkmap-common.toml"
        defaults = (root / "defaults" / filename).read_text(encoding="utf8")
        size = hud["chunkmap"]["minimap_size"]
        position = hud["chunkmap"]["minimap_position"]
        if position != "bottom_right" or type(size) is not int or not 40 <= size <= 200:
            raise ValueError("Review minimap layout")
        values = {"minimap_position": position, "minimap_size": size}
        for key, value in values.items():
            defaults = re.sub("^" + key + " = .*$", key + " = " + json.dumps(value), defaults, flags=re.M)
            if tomllib.loads(defaults)[key] != value:
                raise ValueError("Missing minimap field " + key)
        seed_missing(profile / "config" / filename, defaults)
    for mod, key, low, high in (("inventory_hud_next", "inv_offset_y", -200, 200),
                                 ("gearbox_waila", "offset_y", 0, 400)):
        if f"mod.{mod}:true" in enabled:
            value = hud[mod][key]
            if type(value) is not int or not low <= value <= high:
                raise ValueError("Invalid offset for " + mod)
            seed_missing(profile / "horizon-mods" / ".horizon-mod-data" / mod / key, str(value))
    data = profile / "horizon-mods" / ".horizon-mod-data"
    if "mod.inventory_hud_next:true" in enabled and "mod.chunkmap:true" in enabled:
        inventory = hud["inventory_hud_next"]
        for key in ("potions_enabled", "inv_mini"):
            if type(inventory[key]) is not bool:
                raise ValueError("Invalid inventory toggle: " + key)
            seed_missing(data / "inventory_hud_next" / key, json.dumps(inventory[key]))
        # This viewer uses the client equipment API, including on a dedicated guest.
        mode = inventory["armor_mode"]
        if type(mode) is not int or mode != 1:
            raise ValueError("Review remaining durability display")
        seed_missing(data / "inventory_hud_next/armor_mode", str(mode))
    if "mod.totemcounter:true" in enabled:
        # With either coordinate absent the mod uses its own centered position.
        # Leave a player's partial configuration as-is.
        folder = data / "totemcounter"
        if not any((folder / k).exists() for k in ("x", "y")):
            coords = hud["totemcounter"]
            for key, limit in (("x", 4096), ("y", 2160)):
                if type(coords[key]) is not int or not 0 <= coords[key] <= limit:
                    raise ValueError("Invalid TotemCounter coordinate")
            for key in ("x", "y"):
                seed_missing(folder / key, str(coords[key]))


def seed_outlands(profile):
    seed_outlands_hud(profile)
    settings = json.loads((root / "settings.json").read_bytes())
    overrides = json.loads((root / "atm10.json").read_bytes())["outlands"]
    for mod, values in overrides.items():
        filename = settings[mod]["file"]
        destination = profile / "config" / filename
        if destination.exists():
            continue
        document = json.loads((root / "defaults" / filename).read_bytes())
        for key, value in values.items():
            original = document[key]["value"]
            if type(original) is not type(value):
                raise ValueError(f"Wrong setting type for {mod}.{key}")
            document[key]["value"] = value
        seed_missing(destination, json.dumps(document, indent=2) + "\n")


def seed_stock_client_mod_data(profile):
    """Seed only the verified WASM JEI setting keys."""
    mod_id = "jei_horizon"
    flags = profile / "horizon-mods.txt"
    if flags.is_file() and f"mod.{mod_id}:true" not in {
        line.strip() for line in flags.read_text(encoding="utf-8-sig").splitlines()
    }:
        return
    values = json.loads((root / "atm10.json").read_bytes())["stock_client_mod_data"][mod_id]
    limits = {"max_rows": (1, 100), "max_columns": (2, 100)}
    for key, value in values.items():
        minimum, maximum = limits[key]
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError(f"Invalid {mod_id}.{key}")
        seed_missing(profile / "horizon-mods" / ".horizon-mod-data" / mod_id / key, str(value))


def default_text(rule):
    text = (root / "defaults" / rule["file"]).read_text("utf8")
    for key, value in rule["recommended"].items():
        minimum, maximum = rule["valid"][key]
        if type(value) is not int or not minimum <= value <= maximum:
            raise ValueError(key)
        text = re.sub("^" + re.escape(key) + r" = .*$", f"{key} = {value}", text, flags=re.M)
        assert tomllib.loads(text)[key] == value
    return text


def apply(profile, expanded=False):
    for i,r in json.loads((root/'settings.json').read_bytes()).items():
        if not r['file']:continue
        dest=profile/'config'/r['file']
        if dest.exists():continue
        seed_missing(dest, default_text(r))

    seed_stock_client_mod_data(profile)
    if expanded:
        seed_expansion(profile)


def seed_expansion(profile):
    records = json.loads((root / 'expansion.json').read_bytes())
    for record in records.values():
        filename = record['file']
        if filename is None:
            continue
        defaults = json.dumps(record['defaults'], indent=2) + '\n'
        seed_missing(profile / 'config' / filename, defaults)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Seed missing Horizon Infinity config files.')
    parser.add_argument('profile', type=Path)
    parser.add_argument('--expanded', action='store_true')
    parser.add_argument('--outlands', action='store_true', help='Seed missing Outlands client defaults')
    parser.add_argument('--native', action='store_true', help='Seed missing Foundry and Mekanism settings too')
    options = parser.parse_args()
    if options.outlands:
        seed_outlands(options.profile)
    apply(options.profile, expanded=options.expanded or options.outlands)
    if options.native:
        seed_native(options.profile)
