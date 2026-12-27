"""Read the global PvP gamerule in a stopped Horizon 0342a42 world."""

import argparse
from pathlib import Path
import sys
import zlib


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/materials"))
from horizon_chunks import _NBT, _inflate, _read_bounded


RULES_FILE = Path("data/minecraft/game_rules.dat")
KEYS = ("minecraft:pvp", "pvp")
DATA_VERSION = 5141
DEFAULT = "Horizon 0342a42 defaults to PvP enabled."


class _Byte(int):
    """Distinguish an NBT boolean from other numeric tags."""


class _RulesNBT(_NBT):
    def value(self, tag, depth=0):
        value = super().value(tag, depth)
        return _Byte(value) if tag == 1 else value


def check_pvp(world):
    try:
        if not world.is_dir():
            return 2, "Cannot verify PvP. Expected a stopped world directory."
        raw = _inflate(_read_bounded(world / RULES_FILE), 1)
        if len(raw) > 16 << 20:
            return 2, "Cannot verify PvP. game_rules.dat exceeds the Horizon rule-file limit."
        saved = _RulesNBT(raw).root()
    except FileNotFoundError:
        return 2, f"Cannot verify PvP. game_rules.dat is absent. {DEFAULT}"
    except (OSError, ValueError, zlib.error):
        return 2, "Cannot verify PvP. game_rules.dat is unreadable or invalid."

    data = saved.get("data")
    if saved.get("DataVersion") != DATA_VERSION or not isinstance(data, dict):
        return 2, "Cannot verify PvP. The saved gamerule format is unrecognized."
    values = [data[key] for key in KEYS if key in data]
    if not values:
        return 2, f"Cannot verify PvP. The saved PvP rule is absent. {DEFAULT}"
    # The pinned loader has separate rule and world-open paths for aliases and
    # numeric tags. Accept only one explicit value in the canonical Boolean type.
    if len(values) != 1 or not isinstance(values[0], _Byte):
        return 2, "Cannot verify PvP. Expected one saved PvP rule with an NBT byte value."
    if values[0]:
        return 1, "Saved global PvP is enabled."
    return 0, "Saved global PvP is disabled."


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="Exit 0 for explicitly disabled, 1 for explicitly enabled, "
        "or 2 if the saved value cannot be verified. Only the saved global rule is checked.",
    )
    parser.add_argument("world", type=Path, help="stopped world directory")
    args = parser.parse_args(argv)
    status, message = check_pvp(args.world)
    print(message)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
