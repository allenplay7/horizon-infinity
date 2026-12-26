"""Read a marked two-client test fixture and its log history without changing blocks."""
import argparse
import gzip
import json
from pathlib import Path
import re
import runpy
import subprocess
import time

probe = runpy.run_path(str(Path(__file__).with_name("probe-native.py")))


def history(directory):
    rows = []
    logs = directory / "logs"
    files = sorted(logs.glob("*.log.gz"), key=lambda p: p.stat().st_mtime)
    for path in [*files, logs / "latest.log"]:
        with (gzip.open(path, "rt", encoding="utf8", errors="replace") if path.suffix == ".gz"
              else path.open(encoding="utf8", errors="replace")) as stream:
            log = stream.read()
        content = re.search(r"content from (\d+) mod", log)
        if content and all(f"{name} joined the game" in log for name in probe["PLAYERS"]):
            rows.append({"packages":int(content[1]),
                         "controller_read":"refined_storage_horizon:controlador_red" in log,
                         "gem_read":"occultism:spirit_attuned_gem" in log,
                         "balloon_located":"nearest mostructures:air_balloon" in log})
    versions = []
    for row in rows:
        if not versions or versions[-1] != row["packages"]:
            versions.append(row["packages"])
    if versions != [21, 28, 31]:
        raise ValueError(f"Expected the three recorded stages, got {versions}")
    for number, key in [(21, "controller_read"), (28, "gem_read"), (31, "balloon_located")]:
        if not any(row[key] and row["packages"] == number for row in rows):
            raise ValueError(f"No evidence of {key} during stage {number}")
    return rows


def inspect(args):
    directory = probe["guard"](args.directory)
    console = probe["Console"](args.server, directory)
    probe["player_uuids"](console)
    report = {"scope":"One additive local trial on 0342a42, no removals or game version changes",
              "boots_with_two_players":history(directory)}
    console.expect("data get block 41 105 40", "refined_storage_horizon:controlador_red")
    console.expect("execute if block 51 106 40 minecraft:cactus", probe["CONDITIONAL_PASS"])
    console.expect("data get entity TestOne Inventory", "minecraft:sharpness")
    report["cactus"] = True
    report["sharpness"] = True

    def control(name, *command):
        data = json.loads(subprocess.check_output(
            [args.ctl, "--socket", name+".sock", "--timeout", "8", *command],
            cwd=directory.parent / name, timeout=12))
        if data.get("error"):
            raise ValueError(data["error"])
        return data

    def check_menu(name, action, screen, items):
        if control(name, "ui")["screen"] != "playing":
            raise ValueError(f"{name} must be in game with no menu open")
        control(name, *action)
        time.sleep(.6)
        try:
            if control(name, "ui")["screen"] != screen:
                raise ValueError(f"{name} could not open {screen}")
            slots = {s["slot"]:s["stack"] for s in control(name, "menu")["slots"]}
            for slot, (item, count) in items.items():
                stack = slots.get(slot, {})
                if (stack.get("item"),stack.get("count")) != (item,count):
                    raise ValueError(f"Unexpected slot {slot} on {name}")
            return {slot:{"id":item,"count":count} for slot,(item,count) in items.items()}
        finally:
            control(name, "close")
            time.sleep(.25)

    check_menu("TestTwo", ["interact","41","105","40"], "container", {})
    report["creative_controller_opened"] = True
    report["enchanting_table"] = check_menu("TestOne", ["interact","49","105","42"], "station",
                                             {600:("minecraft:iron_sword",1),601:("minecraft:lapis_lazuli",6)})
    report["equipment"] = check_menu("TestTwo", ["key","g","tap"], "container",
                                    {306:("things:mining_gloves",1),310:("trinketlantern:carry_lantern",1)})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("server", type=Path)
    parser.add_argument("ctl", type=Path)
    opt = parser.parse_args()
    opt.ctl = opt.ctl.resolve(strict=True)
    print(json.dumps(inspect(opt), indent=2))

