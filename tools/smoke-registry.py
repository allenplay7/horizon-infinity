"""Install the listed pack in a new game folder and verify Survival crafting across a restart."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import runpy
import subprocess
import time

TOOLS = Path(__file__).resolve().parent
INSTALL = runpy.run_path(str(TOOLS / "install-registry.py"))
SCAN = runpy.run_path(str(TOOLS / "check-session.py"))["scan"]
WORLD = "ListedSurvival"
TABLE = (164, 72, 158)
COBBLE = "minecraft:cobblestone"
COMPRESSED = "vastcompressed:cobblestone_1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def wait_for(test, seconds, message):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if result := test():
            return result
        time.sleep(0.15)
    raise TimeoutError(message)


def inspect_run(log, report, live_chunks):
    text = log.read_text(encoding="utf8", errors="replace")
    require("Horizon Nightly 2026-12-25 · 0342a42" in text, "Unexpected Horizon build")
    require(text.count("wasm mods loaded (") == 1 and "wasm mods loaded (18)" in text, "Expected 18 WASM modules")
    require(not re.search(r"^\s*(?:Horizon: )?(?:wasm trap:|payload \S+ failed:)", text, re.M),
            f"Runtime failure in {log.name}")
    known = {"intentional-biome-tags", "legacy-template-weights"}
    for (_, name, _), (line, _, _) in SCAN(log, None, None).items():
        require(name in known, f"Check {log.name} at line {line}")
    metrics = json.loads(report.read_bytes())
    require(metrics["error"] is None and live_chunks > 0 and metrics["frames"] > 0,
            "Game reported an error or no rendered world")
    return {"chunks": live_chunks, "frames": metrics["frames"],
            "late_leave_notice": "leave was dropped" in text}


@contextmanager
def client(game, home, stage, result):
    socket = stage + ".sock"
    report = stage + ".json"
    log = home / (stage + ".log")
    command = [game / "horizon-client.exe", "--resources", game / ".local/horizon-client/26.4.1",
               "--game-dir", ".", "--home", ".", "--offscreen", "--control", "--control-socket", socket,
               "--world", WORLD, "--seed", "1", "--width", "900", "--height", "540",
               "--render-distance", "4", "--no-experimental-warning", "--smoke-report", report]
    with log.open("xb") as stream:
        proc = subprocess.Popen(command, cwd=home, stdout=stream, stderr=subprocess.STDOUT,
                                creationflags=0x08000000, env=dict(os.environ, HORIZON_HOME=str(home)))

        def ctl(*args, polling=False):
            if proc.poll() is not None:
                raise RuntimeError(f"Client exited early. Check {log}")
            reply = subprocess.run([game / "horizon-ctl.exe", "--socket", socket, "--timeout", "20",
                                    *map(str, args)], cwd=home, capture_output=True, timeout=25)
            if polling and reply.returncode:
                return None
            data = json.loads(reply.stdout)
            require(not reply.returncode and not data.get("error"),
                    f"{args} failed: {data.get('error', 'control error')}")
            return data

        def ready():
            state = ctl("state", polling=True)
            return state and state.get("world") == WORLD and state.get("screen") == "playing"

        try:
            wait_for(ready, 480, f"No world. Check {log}")
            ctl("wait-ready", 15)
            require(ctl("state")["gamemode"] == "survival", "Expected Survival")
            yield ctl
            # Offscreen shutdown can unload the world before writing the report.
            chunks = ctl("status")["chunks"]
            state = ctl("state")
            require(state["world"] == WORLD and state["screen"] == "playing", "Lost the test world")
            ctl("quit")
            require(proc.wait(timeout=90) == 0, "Client did not exit cleanly")
        finally:
            if proc.poll() is None:
                try:
                    ctl("quit")
                    proc.wait(timeout=30)
                except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
    result[stage] = inspect_run(log, home / report, chunks)


def craft(ctl, items, output, quantity):
    def slots(screen):
        return {s["slot"]: s for s in screen["slots"] if s.get("item")}

    before = ctl("inventory")["counts"].get(output, 0)
    screen = ctl("screen")
    inventory = slots(screen)
    require(not any(100 <= slot <= 200 for slot in inventory), "Grid is not empty")
    require(not screen.get("carried"), "Cursor is not empty")

    plan = []
    expected_grid = {}
    for item, target_slots in items.items():
        targets = tuple(target_slots)
        if not targets:
            continue
        for slot in targets:
            previous_item, count = expected_grid.get(slot, (item, 0))
            require(100 <= slot < 200 and item == previous_item,
                    f"Invalid recipe input slot {slot} for {output}")
            expected_grid[slot] = (item, count + 1)
        sources = [(slot, stack["count"]) for slot, stack in inventory.items()
                   if 0 <= slot < 36 and stack["item"] == item]
        single = next((slot for slot, count in sources if count >= len(targets)), None)
        if single is not None:
            plan.append((single, targets))
            continue
        filled = 0
        for src, count in sources:
            end = min(filled + count, len(targets))
            plan.append((src, targets[filled:end]))
            filled = end
            if filled == len(targets):
                break
        require(filled == len(targets), f"Missing stack for {item}: need {len(targets)}, have {filled}")

    for src, targets in plan:
        ctl("click-slot", src)
        for target in targets:
            ctl("click-slot", target, "right")
        if ctl("screen").get("carried"):
            ctl("click-slot", src)

    def recipe_screen():
        current = ctl("screen")
        if slots(current).get(200, {}).get("item") == output:
            return current
        return None

    screen = wait_for(recipe_screen, 4, f"Missing recipe for {output}")
    preview = slots(screen)[200]
    portion = preview.get("count")
    require(type(portion) is int and portion > 0
            and type(quantity) is int and quantity > 0 and quantity % portion == 0,
            f"Expected yield for {output} must be a positive multiple of the preview count")
    if quantity == portion:
        ctl("click-slot", 200, "shift")
        wait_for(lambda: ctl("inventory")["counts"].get(output, 0) == before + quantity,
                 4, f"Wrong yield for {output}")
        return

    # A prepared result can stop the server's Shift click after one craft,
    # while the client predicts the whole batch. Read progress only after
    # giving the server's correction time to reach the controller.
    def grid_slots(current):
        return {slot: (stack["item"], stack["count"])
                for slot, stack in slots(current).items() if 100 <= slot < 200}

    takes = quantity // portion
    require(expected_grid and all(count % takes == 0 for _, count in expected_grid.values()),
            f"Grid inputs for {output} must divide evenly among the expected crafts")
    inputs = {slot: (item, count // takes) for slot, (item, count) in expected_grid.items()}
    require(grid_slots(screen) == expected_grid and not screen.get("carried"),
            f"Incorrect grid or cursor before crafting {output}")

    gained = 0
    while gained < quantity:
        ctl("click-slot", 200, "shift")
        ctl("wait", 9)
        screen = ctl("screen")
        count = ctl("inventory")["counts"].get(output, 0)
        require(type(count) is int, f"Invalid inventory count for {output}")
        updated = count - before
        require(gained < updated <= quantity and updated % portion == 0,
                f"Wrong batch yield for {output}: gained {updated}, expected progress beyond {gained} up to {quantity}")
        require(not screen.get("carried"), f"Cursor is not empty after crafting {output}")
        remaining = (quantity - updated) // portion
        expected = {
            slot: (item, count * remaining) for slot, (item, count) in inputs.items() if remaining
        }
        require(grid_slots(screen) == expected, f"Unexpected grid after crafting {output}")
        preview = slots(screen).get(200)
        if remaining:
            require(preview and preview["item"] == output and type(preview.get("count")) is int and preview["count"] == portion,
                    f"Unexpected recipe preview while crafting {output}")
        else:
            require(preview is None, f"Unexpected recipe preview after crafting {output}")
        gained = updated


def gather(ctl):
    require(not ctl("inventory")["counts"], "Expected a new character")
    ctl("goto", 164, 74, 158, "--near", 2, "--timeout", 12)
    for y in (75, 74):
        if ctl("block", 163, y, 158)["block"] == "minecraft:oak_leaves":
            ctl("break", 163, y, 158)
    ctl("break", 164, 74, 158)
    ctl("goto", 164, 74, 158, "--near", 1.4, "--timeout", 10)
    for y in (73, 72):
        ctl("break", 164, y, 158)
    ctl("open-inventory")
    planks = "minecraft:oak_planks"
    craft(ctl, {"minecraft:oak_log": [100] * 3}, planks, 12)
    craft(ctl, {planks: range(100, 104)}, "minecraft:crafting_table", 1)
    craft(ctl, {planks: [100, 102]}, "minecraft:stick", 4)
    ctl("close")
    ctl("place", *TABLE, "--item", "crafting_table")
    ctl("interact", *TABLE)
    craft(ctl, {planks: [100, 101, 102], "minecraft:stick": [104, 107]}, "minecraft:wooden_pickaxe", 1)
    ctl("close")
    ctl("select", "wooden_pickaxe")
    ctl("goto", 161, 71, 156, "--near", 1.2, "--timeout", 12)
    for x, y, z in [(161, 70, 156), *((x, 70, z) for z in (155, 154) for x in (161, 160, 162)),
                    (161, 69, 155), (161, 69, 154)]:
        require(ctl("break", x, y, z)["block_before"] == "minecraft:stone", "Unexpected mining site")
    ctl("goto", 164, 73, 158, "--near", 2, "--timeout", 12)
    # A seed-1 oak leaf can still block the return path before it decays.
    if ctl("block", 163, 72, 158)["block"] == "minecraft:oak_leaves":
        ctl("break", 163, 72, 158)
    ctl("interact", *TABLE)
    require(ctl("inventory")["counts"].get(COBBLE) == 9, "Expected nine mined cobblestone")
    craft(ctl, {COBBLE: range(100, 109)}, COMPRESSED, 1)
    ctl("close")
    inventory = ctl("inventory")["counts"]
    require(COBBLE not in inventory and inventory.get(COMPRESSED) == 1, "Compression failed")
    return inventory


def require_instance(rows, pack, profile):
    entry = INSTALL["require_instance"](rows, pack, profile)
    return {"id": entry["id"], "selected_after_install": entry["selected"]}


def clean_install(launcher, root, pack, data):
    # A prepared engine can mask removed WebAssembly imports during installation.
    # Only the later gameplay trial should have access to that build.
    scratch = root / "launcher-test"
    scratch.mkdir()
    env = dict(os.environ, HORIZON_HOME=str(root), HORIZON_LAUNCHER_HOME=str(scratch / "launcher"),
               HORIZON_LAUNCHER_LOCATION_FILE=str(scratch / "location.json"),
               HORIZON_LAUNCHER_NO_SELF_UPDATE="1", HORIZON_NO_AUDIO="1")
    for key in ("HORIZON_LAUNCHER_TRASH", "HORIZON_LAUNCHER_CLIPBOARD", "HORIZON_LAUNCHER_DESKTOP",
                "XDG_CONFIG_HOME", "XDG_DATA_HOME"):
        env[key] = str(scratch / key)
    env.pop("HORIZON_MOD_INDEX", None)
    # Use the launcher's own catalog and version selection, just like the Modpacks
    # page. Only start the client after the selected release and all pins match.
    profile = root / "horizon-packs" / pack["id"]
    if os.path.lexists(profile):
        raise ValueError("Refusing an existing pack instance")
    subprocess.run([str(launcher), "mods", "install", pack["id"], "--source", "horizon", "--json"],
                   env=env, stdout=subprocess.DEVNULL, check=True)
    INSTALL["verify"](profile, pack, data, fresh=True)
    rows = json.loads(subprocess.check_output([str(launcher), "instance", "list", "--json"], env=env))
    return require_instance(rows, pack, profile)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path, help="Prepared nightly-2026-12-25-0342a42 directory")
    parser.add_argument("output", type=Path, help="New private test folder. Retained for inspection")
    parser.add_argument("--launcher", type=Path, default=Path(os.environ.get("LOCALAPPDATA", ".")) /
                        "Programs/Horizon Launcher/horizon-launcher.exe")
    args = parser.parse_args()
    game = args.game.resolve()
    root = args.output.absolute()
    require(game.name == "nightly-2026-12-25-0342a42" and (game / "horizon-ctl.exe").is_file()
            and (game / ".local/horizon-client/26.4.1").is_dir(), "Expected the prepared pinned nightly")
    pack, data = INSTALL["release"]()
    root.mkdir(parents=True, exist_ok=False)
    instance = clean_install(args.launcher.resolve(), root, pack, data)
    profile = root / "horizon-packs" / pack["id"]
    home = profile / "home"
    require(not (home / "saves" / WORLD).exists(), "Refusing an existing world")
    result = {"instance": instance, "version": pack["version"], "sha256": sha256(data).hexdigest(), "seed": 1}
    with client(game, home, "fresh", result) as ctl:
        saved = result["saved"] = gather(ctl)
        ctl("save")
    require((home / "saves" / WORLD / "level.dat").is_file(), "No saved level")
    with client(game, home, "reopen", result) as ctl:
        require(ctl("block", *TABLE)["block"] == "minecraft:crafting_table", "Missing saved table")
        require(ctl("inventory")["counts"] == saved, "Changed inventory on reopen")
        ctl("open-inventory")
        craft(ctl, {COMPRESSED: [100]}, COBBLE, 9)
        ctl("close")
        actual = result["unpacked"] = ctl("inventory")["counts"]
        require(actual == {k: v for k, v in saved.items() if k != COMPRESSED} | {COBBLE: 9},
                "Unexpected inventory after unpacking")
    INSTALL["verify"](profile, pack, data)
    (root / "survival.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print("Survival mining, compression, restart and unpacking passed.")


if __name__ == "__main__":
    main()
