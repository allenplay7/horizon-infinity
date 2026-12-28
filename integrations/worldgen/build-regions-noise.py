"""Build a local Regions Unexplored trial with two 26.4.1 noise definitions.

This archive repair changes the two noise definitions and the package version.
It supplies no biome placement or world preset.
"""

import argparse
from copy import copy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile


STOCK_SHA256 = "880ec70cc301c261ee633ea529c588e7ffaaaf5ad6e2148296cfaba03703a58e"
STOCK_VERSION = "0.5.12"
TRIAL_VERSION = "0.5.12+infinity.1"
MANIFEST = "horizon-mod.toml"
NOISE_PATH = "data/regions_unexplored/worldgen/noise/"
# The values follow Horizon 0342a42's horizon-port-pack/src/upgrade/noise.rs.
# The parity base amplitude preserves the old normalization. In the new codec
# the default octave count is one and omitted modifiers all equal one.
NOISES = {
    NOISE_PATH + "shield.json": (
        {"firstOctave": -5, "amplitudes": [1.0, 1.0, 1.0]},
        {"base_octave": -5, "octave_count": 3, "base_amplitude": 0.9381732587751008},
    ),
    NOISE_PATH + "weighted.json": (
        {"firstOctave": 0, "amplitudes": [1.0]},
        {"base_octave": 0, "base_amplitude": 0.955388882960065},
    ),
}


def materialize(data: bytes) -> bytes:
    if sha256(data).hexdigest() != STOCK_SHA256:
        raise ValueError("Expected the exact stock Regions Unexplored 0.5.12 archive")

    result = BytesIO()
    with ZipFile(BytesIO(data)) as stock, ZipFile(result, "w") as trial:
        names = stock.namelist()
        if len(set(names)) != len(names) or not {MANIFEST, *NOISES}.issubset(names):
            raise ValueError("Unexpected Regions Unexplored archive members")
        manifest = stock.read(MANIFEST)
        stock_version = f'version = "{STOCK_VERSION}"'.encode()
        if manifest.count(stock_version) != 1:
            raise ValueError("Unexpected Regions Unexplored manifest version")
        replacements = {
            MANIFEST: manifest.replace(stock_version, f'version = "{TRIAL_VERSION}"'.encode())
        }
        for name, (original, converted) in NOISES.items():
            if json.loads(stock.read(name)) != original:
                raise ValueError(f"Unexpected stock noise definition in {name}")
            replacements[name] = (json.dumps(converted, indent=2, sort_keys=True) + "\n").encode()
        trial.comment = stock.comment
        for entry in stock.infolist():
            payload = replacements[entry.filename] if entry.filename in replacements else stock.read(entry)
            trial.writestr(copy(entry), payload)
    return result.getvalue()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path, help="Pinned stock Regions Unexplored 0.5.12 archive")
    parser.add_argument("output", type=Path, help="New local trial archive")
    args = parser.parse_args(argv)
    try:
        data = materialize(args.stock.read_bytes())
        with args.output.open("xb") as output:
            output.write(data)
    except (BadZipFile, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"{TRIAL_VERSION} {sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
