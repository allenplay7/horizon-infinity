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


def seed_outlands(profile):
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


def apply(profile, expanded=False):
    for i,r in json.loads((root/'settings.json').read_bytes()).items():
        if not r['file']:continue
        dest=profile/'config'/r['file']
        if dest.exists():continue
        text=(root/'defaults'/r['file']).read_text('utf8')
        for k,n in r['recommended'].items():
            lo,hi=r['valid'][k]
            if type(n)!=int or not lo<=n<=hi:raise ValueError(k)
            text=re.sub('^'+re.escape(k)+r' = .*$',f'{k} = {n}',text,flags=re.M)
            assert tomllib.loads(text)[k]==n
        seed_missing(dest, text)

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
