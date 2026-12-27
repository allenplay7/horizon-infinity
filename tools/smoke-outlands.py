"""Smoke-test the complete Outlands installer on the pinned Windows client."""
import argparse
from contextlib import redirect_stdout
import gzip
from hashlib import file_digest
import io
import json
import math
import os
from pathlib import Path
import re
import runpy
import struct
import subprocess
import tempfile
import zlib


TOOLS = Path(__file__).resolve().parent
BUILD = "nightly-2026-12-25-0342a42"
WORLD = "InfinityOutlandsPlus"
FRAMES = 1800
WASM_COUNT = 31
# Horizon prints overlapping summary and directory counts on each world reload.
UNREAD = {
    ("nullscape", "worldgen"): 2,
    ("nullscape", "worldgen/configured_surface_builder"): 2,
    ("structory-towers", "tags/worldgen/structure"): 1,
    ("structory-towers", "worldgen"): 1,
    ("structory", "tags/worldgen/structure"): 1,
    ("structory", "worldgen"): 1,
    ("structory", "worldgen/structure"): 1,
    ("towns-and-towers", "tags/worldgen/structure"): 4,
}
UNREAD_LINE = re.compile(
    r"Horizon: data pack worldgen: file/([a-z0-9_-]+)\.zip: ([a-z_/]+): (\d+) files the generator does not read$"
)
METRICS = ("chunks", "meshed_sections", "frames", "generated", "elapsed_seconds")


class SimulatedLauncher:
    def __init__(self, home, native_tag=None):
        self.native_tag = native_tag
        self.home = home
        self.rows = [{"id": "original", "name": "Original", "home": str(home.parent / "original"),
                      "selected": True}]

    def __call__(self, launcher, action, *args):
        if launcher != "unused-launcher":
            raise ValueError("Unexpected launcher in the smoke installation")
        if action == "list" and not args:
            return [row.copy() for row in self.rows]
        if action == "create" and len(args) == 1 and len(self.rows) == 1:
            self.rows[0]["selected"] = False
            self.rows.append({"id": "smoke", "name": args[0], "home": str(self.home), "selected": True})
        elif action == "version" and args == ("smoke", BUILD):
            self.rows[1]["version"] = BUILD
        elif action == "select" and args == ("original",):
            self.rows[0]["selected"] = True
            self.rows[1]["selected"] = False
        else:
            raise ValueError(f"Unexpected simulated instance operation: {action}")

    def query(self, group, action, *args):
        if group != "instance":
            raise ValueError("Unexpected launcher command")
        return self("unused-launcher", action, *args)

    def build(self, project, ident):
        if ident != "smoke" or not self.native_tag or not (project / "Cargo.toml").is_file():
            raise ValueError("Expected the checked viewer source and an existing build")
        self.rows[1]["version"] = self.native_tag


def install_profile(home, viewer=None, native=None, *, ae2_terminal=False):
    installer = runpy.run_path(str(TOOLS / "install.py"))
    install = installer["install"]
    args = ["unused-launcher", "--outlands"]
    if ae2_terminal:
        args.append("--ae2-terminal")
    adapter = SimulatedLauncher(home, native.name if native else None)
    install.__globals__["instance_cli"] = adapter
    if native:
        def switch(launcher, ident):
            return viewer["change"](adapter, native.parent, ident, None, True, True)
        args.extend(["--native-jei", "--trust-native-code"])
        install.__globals__["install_native_viewer"] = switch
    with redirect_stdout(io.StringIO()):
        install(installer["parse_args"](args))
    if native and adapter.rows[1]["version"] != native.name:
        raise ValueError("Installer did not select the native viewer")


def level_saved(path):
    """Check a bounded gzip save envelope and the root Data NBT compound."""
    if path.is_symlink() or not path.is_file():
        return False
    try:
        with gzip.open(path, "rb") as source:
            data = source.read(16 * 1024 * 1024 + 1)
        if len(data) < 12 or len(data) > 16 * 1024 * 1024 or data[0] != 10:
            return False
        root_end = 3 + struct.unpack_from(">H", data, 1)[0]
        return data[root_end:root_end + 7] == b"\x0a\x00\x04Data" and data.endswith(b"\x00\x00")
    except (OSError, EOFError, zlib.error):
        return False


def telemetry(path):
    try:
        report = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise ValueError("Missing or invalid smoke report") from exc
    if not isinstance(report, dict) or "error" not in report or report["error"] is not None:
        raise ValueError("Client reported a smoke error")
    result = {}
    for key in METRICS:
        value = report.get(key)
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid smoke metric {key}")
        result[key] = value
    if not result["chunks"] or not result["meshed_sections"] or result["frames"] < FRAMES:
        raise ValueError("Smoke report lacks world chunks, meshes or the required frames")
    return result


def audit_log(path, classify, prefix, expected):
    failures = []
    counts = []
    notices = {}
    joined = False
    map_closed = False
    with path.open(encoding="utf-8-sig", errors="replace") as log:
        for number, line in enumerate(log, 1):
            match = re.search(r"\bwasm mods loaded \((\d+)\)", line)
            if match:
                counts.append(int(match.group(1)))
            if "chunkmap: map client joined" in line:
                joined = True
                map_closed = False
            if joined and re.search(r"chunkmap: saved [0-9]+ map regions on leaving .*[(]0 left in the journal[)]", line):
                map_closed = True
            finding = classify(line.rstrip())
            severity = prefix.match(line)
            error = severity and (severity.group(1) or severity.group(2)) in ("ERROR", "FATAL")
            if error:
                failures.append(number)
            elif "leave was dropped" in line:
                # The solo client sometimes tears down its LAN hub before the
                # disconnect notification arrives. Keep the warning in evidence.
                if map_closed and "the hub keeps its guest" in line:
                    notices["late-leave-on-shutdown"] = notices.get("late-leave-on-shutdown", 0) + 1
                else:
                    failures.append(number)
            elif "data pack worldgen:" in line and "generator does not read" in line:
                unread = UNREAD_LINE.search(line.rstrip())
                if not unread or UNREAD.get(unread.group(1, 2)) != int(unread.group(3)):
                    failures.append(number)
                else:
                    # Keep counts per path, never sum parent and child folders.
                    notices["unread:" + unread[1] + "/" + unread[2]] = int(unread[3])
            elif finding:
                kind, name, _ = finding
                if kind == "data" and name in ("intentional-biome-tags", "silentgems-source"):
                    notices[name] = notices.get(name, 0) + 1
                else:
                    failures.append(number)
            elif re.match(r"\s*(?:wasm trap:|payload \S+ failed:)", line):
                failures.append(number)
    issues = []
    if counts != [expected]:
        issues.append(f"Expected one WASM load count of {expected}, saw {counts}")
    if not joined:
        issues.append("Chunk Map did not report a client join")
    if failures:
        locations = ", ".join(map(str, failures[:8]))
        issues.append(f"{len(failures)} runtime diagnostic(s) in log at line(s) {locations}")
    return counts, joined, issues, notices


def single_crafting_load(log):
    """A fresh or reopened solo smoke stage has one join and no live reloads."""
    with log.open(encoding="utf-8-sig", errors="replace") as stream:
        events = [event[1] for line in stream
                  if (event := re.search(r"JEI crafting (host read starting|read:|ready:|unavailable)", line))]
    return events == ["host read starting", "read:", "ready:"]


def check_crafting(log):
    """A successful client exit can hide an empty or interrupted recipe index."""
    last = None
    with log.open(encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            if ("JEI crafting read:" in line or "JEI crafting host read starting" in line
                    or "JEI crafting unavailable until the next recipe update:" in line):
                last = None  # a reload cancels any prior result
            match = re.search(r"JEI crafting ready: (\d+) recipes, (\d+) slices, longest (\d+) ms", line)
            if match:
                last = dict(zip(("recipes", "slices", "longest_ms"), map(int, match.groups())))
    return last


MAP_SCAN = re.compile(r"chunkmap: folder scan ready: (\d+) entries, (\d+) pages, "
                      r"longest (\d+) ms, (\d+) loose files left$")
MAP_SAVE = re.compile(r"chunkmap: saved \d+ map regions on leaving in \d+ ms "
                      r"\((\d+) left in the journal\)$")
MAP_ISSUE = re.compile(r"chunkmap: (?:folder scan incomplete:|incomplete folder scan after retries:|"
                       r"\d+ map regions could not be saved\b)")


def check_map_scan(log):
    """Require the latest map load to finish scanning and leave an empty journal."""
    scan = journal_left = None
    loaded = folder_seen = False
    failed_lines = []
    with log.open(encoding="utf-8-sig", errors="replace") as stream:
        for number, line in enumerate(stream, 1):
            if "chunkmap: map data folder " in line:
                loaded = folder_seen = True
                scan = journal_left = None
            elif "chunkmap: map client joined" in line and not folder_seen:
                # Older log formats and truncated excerpts may only have the server join.
                loaded = True
                scan = journal_left = None
            if MAP_ISSUE.search(line):
                failed_lines.append(number)
            if not loaded:
                continue
            ready = MAP_SCAN.search(line.rstrip())
            if ready:
                scan = dict(zip(("entries", "pages", "peak_ms", "loose_files"), map(int, ready.groups())))
            saved = MAP_SAVE.search(line.rstrip())
            if saved:
                journal_left = int(saved[1])
                loaded = folder_seen = False
    failures = []
    if not scan or not scan["pages"]:
        failures.append("Chunk Map did not report a complete folder scan for the last map load")
    if journal_left is None:
        failures.append("Chunk Map did not report a save on leaving the last map load")
    elif journal_left:
        failures.append(f"Chunk Map reported {journal_left} region(s) left in the journal on leaving")
    if failed_lines:
        lines = ", ".join(map(str, failed_lines[:8]))
        failures.append(f"Chunk Map reported an incomplete scan or save at line(s) {lines}")
    return scan, journal_left, failures


def run_stage(game, resources, home, output, stage, classifier, expected):
    report = home / f"{stage}.json"
    log = output / f"{stage}.log"
    cmd = [str(game / "horizon-client.exe"), "--resources", str(resources), "--home", ".",
           "--game-dir", ".", "--world", WORLD, "--seed", "4242", "--width", "960", "--height", "600",
           "--render-distance", "4", "--world-frames", str(FRAMES), "--smoke-report", report.name,
           "--no-experimental-warning"]
    failures = []
    with log.open("xb") as stream:
        try:
            proc = subprocess.run(cmd, cwd=home, stdout=stream, stderr=subprocess.STDOUT,
                                  timeout=900, creationflags=0x08000000)
            if proc.returncode:
                failures.append(f"Client exited with code {proc.returncode}")
        except subprocess.TimeoutExpired:
            failures.append("Client exceeded the smoke timeout")
        except OSError:
            failures.append("Could not start the pinned client")
    try:
        metrics = telemetry(report)
    except ValueError as exc:
        metrics = None
        failures.append(str(exc))
    counts, joined, log_failures, notices = audit_log(log, classifier["classify"], classifier["PREFIX"], expected)
    map_scan, map_journal_left, map_failures = check_map_scan(log)
    crafting = None
    if expected == WASM_COUNT:
        crafting = check_crafting(log)
        if not crafting or crafting["recipes"] != 5588 or crafting["slices"] < 22:
            log_failures.append("Expected the complete 5,588-recipe JEI index in batches of at most 256")
        elif not single_crafting_load(log):
            log_failures.append("Expected one JEI host read and one completed index for this solo launch")
    saved = level_saved(home / "saves" / WORLD / "level.dat")
    if not saved:
        failures.append("No valid saved level.dat")
    return {"stage": stage, "crafting": crafting, "wasm_counts": counts, "map_joined": joined,
            "map_scan": map_scan, "map_journal_left": map_journal_left, "saved": saved,
            "notices": notices, "report": metrics, "failures": failures + log_failures + map_failures}


def verify_edition(home, label, pin):
    path = home / "horizon-mods" / pin["file"]
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected {label} {pin['version']} in {path.name}")
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    if digest != pin["sha256"]:
        raise ValueError(f"Expected exact {label} {pin['version']} in {path.name}")
    return {"version": pin["version"], "sha256": digest}


def smoke(game, output, work_dir=None, *, native_tag=None, trust=False, ae2_terminal=False, ae2_controls=False):
    game = game.resolve()
    output = output.resolve()
    resources = game / ".local/horizon-client/26.4.1"
    if (game.name != BUILD or not (game / "horizon-client.exe").is_file()
            or not (game / "horizon-wasm-std.wasm").is_file()
            or not all((resources / item).is_dir() for item in ("assets", "data", "worldgen"))):
        raise ValueError(f"Expected the installed Windows {BUILD} directory with prepared 26.4.1 resources")
    if bool(native_tag) != trust:
        raise ValueError("Use --native-jei BUILD_TAG and --trust-native-code together")
    if ae2_controls and (native_tag or ae2_terminal):
        raise ValueError("Use --ae2-controls by itself for the Full Outlands WASM viewer trial")
    viewer = native = None
    install_options = {"ae2_terminal": True} if ae2_terminal or ae2_controls else {}
    options = {"require_defaults": True, "hud": True}
    if ae2_controls:
        options["ae2_controls"] = True
    elif ae2_terminal:
        options["ae2_terminal"] = True
    if native_tag:
        viewer = runpy.run_path(str(TOOLS / "outlands-viewer.py"))
        native = viewer["verify"](game.parent, native_tag)
        if not (native / "horizon-client.exe").is_file():
            raise ValueError("Missing native client")
        options["native_jei"] = True
    output.mkdir()
    audit = runpy.run_path(str(TOOLS / "check-outlands.py"))
    check = audit["check"]
    classifier = runpy.run_path(str(TOOLS / "check-session.py"))
    editions = {}
    if ae2_terminal or ae2_controls:
        terminal = audit["read"]("pack/workshop-terminal.json")["ae2"]
        editions["ae2"] = terminal
        if not native:
            editions["jei"] = audit["read"]("pack/jei-batches.json")
    if ae2_controls:
        ae2 = runpy.run_path(str(TOOLS / "outlands-ae2.py"))
        repair = ae2["repair"]
        stock = audit["read"]("pack/pack.lock.json")["ae2_horizon"]
        editions["ae2"] = ae2["_controls"](stock)
        cache = Path(os.getenv("INFINITY_CACHE", TOOLS.parent / ".cache"))
    runs = []
    observed = {}
    with tempfile.TemporaryDirectory(prefix="infinity-outlands-smoke-", dir=work_dir) as temporary:
        home = Path(temporary) / "profile"
        if native:
            install_profile(home, viewer, native, **install_options)
        else:
            install_profile(home, **install_options)
        if ae2_controls:
            verify_edition(home, "AE2", terminal)
            if repair([home], cache, stock, controls=True) != 1:
                raise ValueError("Expected to apply the AE2 controls trial to the disposable profile")
        try:
            problems = check(home, **options)
            if problems:
                raise ValueError("Installed defaults failed verification: " + "; ".join(problems))
            for stage in ("fresh", "reopen"):
                if stage == "reopen" and not runs[0]["saved"]:
                    break
                for key, pin in editions.items():
                    verify_edition(home, key.upper(), pin)
                runs.append(run_stage(native or game, resources, home, output, stage, classifier,
                                      WASM_COUNT - 1 if native else WASM_COUNT))
            problems = check(home, **options)
            observed = {key: verify_edition(home, key.upper(), pin) for key, pin in editions.items()}
        finally:
            if ae2_controls:
                if repair([home], cache, stock, restore=True, controls=True) != 1:
                    raise ValueError("Expected to undo the AE2 controls trial on the disposable profile")
                observed["ae2_controls_undo"] = verify_edition(home, "AE2", terminal)
    result = {"build": native_tag or BUILD, "world": WORLD, "runs": runs, "file_errors": len(problems)}
    result.update(observed)
    if ae2_terminal:
        result["ae2_terminal"] = True
    if ae2_controls:
        result["ae2_controls"] = True
    with (output / "results.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    if problems or len(runs) != 2 or any(run["failures"] for run in runs):
        print(f"Outlands smoke failed. See {output / 'results.json'} and stage logs.")
        return 1
    print(f"Outlands fresh and reopen passed. See {output / 'results.json'}.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", type=Path, help=f"Installed {BUILD} directory")
    parser.add_argument("results", type=Path, help="New results directory")
    parser.add_argument("--work-dir", type=Path, default=os.environ.get("INFINITY_TEST_DIR"),
                        help="Existing scratch directory for the disposable profile, preferably on the cache drive")
    parser.add_argument("--native-jei", metavar="BUILD_TAG",
                        help="Reuse the installed native JEI build beside the pinned nightly")
    ae2 = parser.add_mutually_exclusive_group()
    ae2.add_argument("--ae2-terminal", action="store_true",
                     help="Install and verify the Full Outlands AE2 terminal patch (+infinity.4)")
    ae2.add_argument("--ae2-controls", action="store_true",
                     help="Try the Full Outlands AE2 controls patch (+infinity.7) with the current WASM viewer")
    parser.add_argument("--trust-native-code", action="store_true",
                        help="Run the specified installed build with your Windows account permissions")
    args = parser.parse_args()
    try:
        return smoke(args.version, args.results, args.work_dir, native_tag=args.native_jei,
                     trust=args.trust_native_code, ae2_terminal=args.ae2_terminal, ae2_controls=args.ae2_controls)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
