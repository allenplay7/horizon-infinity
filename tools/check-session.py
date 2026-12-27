import argparse
import gzip
import re
import sys
from pathlib import Path


ACTIONS = {
    "mod-load": "Check the named archive, revision, side, and dependencies.",
    "trap": "Retest the named hook and record the action that triggers it.",
    "error": "Inspect the surrounding log and compare with the previous session.",
    "data": "Inspect the named resource and verify the intended world overlay.",
    "notice": "Check whether the affected feature recovers when retried.",
}

# Match the original diagnostic and resource together. Known findings remain
# visible. Findings other than notices and intentional tag replacement require acknowledgement.
KNOWN = {
    "intentional-biome-tags": (
        r"mod (?:betterdeserttemples replaces data/minecraft/tags/worldgen/biome/has_structure/desert_pyramid\.json|betteroceanmonuments replaces data/minecraft/tags/worldgen/biome/required_ocean_monument_surrounding\.json): vanilla's entries are left out",
        "data", "Verify the replacement is intended for this profile.",
    ),
    "silentgems-source": (
        r"mod silentgems: data/silentgems/worldgen/configured_feature/(?:overworld|the_nether|the_end)/[a-z_]+_ore\.json: not read: the world generator does not read this file from mods$",
        "data", "Check the ore overlay and any separate unresolved feature diagnostics.",
    ),
    "regions-noise": (
        r"mod regions_unexplored: its noises and density functions are left out: invalid world generation field: base_octave$",
        "data", "Verify the Regions Unexplored world overlay in the target dimension.",
    ),
    "xnet-blockstates": (
        r"blockstate definition assets/xnet/blockstates/(?:antenna|antenna_base|antenna_dish|redstone_proxy|redstone_proxy_upd)\.json not loaded: unknown multipart property$",
        "data", "Check the affected XNet blocks on the client.",
    ),
    "storagedelight-command": (
        r"a client command was left out: `storagedelight client`: vanilla has /storagedelight$",
        "mod-load", "Test the Storage Delight command separately from item content.",
    ),
    "layered-atlases": (
        r"a pack's atlas file skipped: sources\[0\]: unknown sprite source type (?:farmersdelight|expandeddelight|toms_storage|things):layers$",
        "data", "Check the affected sprites in a client session.",
    ),
    "lootr-advancements": (
        r"mod lootr: invalid data file data/lootr/advancement/(?:100loot|10loot|1barrel|1chest|1shulker|25loot|50loot|root|trapped_chest)\.json skipped: .*Unknown minecraft:trigger_type lootr:(?:score|barrel_opened|chest_opened|shulker_opened|trapped_chest)\b",
        "data", "Test loot interaction separately. These advancements were skipped.",
    ),
    "vaststar-recipe": (
        r"mod vaststar: invalid data file data/vaststar/recipe/valor_core\.json skipped: .*unknown item vastadventures:gem_solar\b",
        "data", "Check that the world recipe overlay supplies Valor Core.",
    ),
    "legacy-template-weights": (
        r"template pool (?:repurposed_structures:mineshafts/[a-z_]+/main_start|betterdeserttemples:[a-z_/]*hall_doorway|betterjungletemples:[a-z_/]*prop_statue) is left out: weight: Value (?:1000|5000) outside of range \[1:150\]$",
        "data", "Check the template-pool overlay before generating new chunks.",
    ),
    "silentgems-unresolved": (
        r"\s*(silentgems:(?:overworld|the_nether|the_end)/[a-z_]+_ore): unknown feature reference \1$",
        "data", "Check the configured-feature overlay. These ores cannot generate.",
    ),
    "chunkmap-incomplete": (
        r"(?:wasm mod libchunkmap\.so: )?chunkmap: (?:folder scan incomplete:|incomplete folder scan after retries:|[0-9]+ map regions could not be saved)",
        "error", "Map files could not be fully scanned or saved. Keep the original files and check docs/map-recovery.md.",
    ),
    "chunkmap-epoch-budget": (
        r"wasm mod libchunkmap\.so stopped its group: .*epoch deadline:",
        "trap", "If reopening a mapped world failed, stop the client and see docs/map-recovery.md.",
    ),
    "chunkmap-disconnect": (
        r"disconnected: a mod's payload handler failed \(chunkmap\)",
        "error", "Look for an earlier Chunk Map timeout. Check docs/map-recovery.md before changing files.",
    ),
    "ae2-epoch-budget": (
        r"wasm mod libae2_horizon\.so stopped its group: .*epoch deadline:",
        "trap", "Stop moving ME items and restart the affected session. See docs/outlands-terminal.md or docs/workshop-terminal.md.",
    ),
    "ae2-wasm-busy": (
        r"wasm mod libae2_horizon\.so export \d+: its wasm group is busy"
        r"(?:: held (?:by mod \S+ export \d+ on thread .+ for \d+ ms|outside a guest call); this call waited \d+ ms)?$",
        "notice", "Horizon refused an AE2 call while its WASM group was occupied. If an ME screen stalls, reopen it and "
        "check item counts or job status before retrying. Save and restart the session if the screen stays stuck.",
    ),
    "jei-crafting-unavailable": (
        r"wasm mod libjei_horizon\.so: JEI crafting unavailable until the next recipe update:",
        "error", "JEI could not index the crafting reply. Save the log, reconnect and verify the recipe list.",
    ),
    "jei-epoch-budget": (
        r"wasm mod libjei_horizon\.so stopped its group: .*epoch deadline:",
        "trap", "Horizon stopped JEI after a WASM call timed out. Restart the client or use the built-in recipe book. "
        "For recurring timeouts, see docs/outlands-viewer.md.",
    ),
    "waila-disconnect": (
        r"disconnected: a mod's payload handler failed \(gearbox_waila\)",
        "error", "Ask the host to check the server log for a WAILA fault. See docs/outlands-multiplayer.md#block-details-after-a-disconnect.",
    ),
    "waila-callback-fault": (
        r"wasm mod libgearbox_waila\.so stopped its group: Callback, depth \d+, active epoch budget \d+: fault:",
        "trap", "If block details stopped after a disconnect, see docs/outlands-multiplayer.md#block-details-after-a-disconnect.",
    ),
}
PREFIX = re.compile(
    r"^\[[^\]]+\]\s*\[[^\]]+/(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\]:\s*"
    r"|^(?:(?:\S+T\S+|\d\d:\d\d:\d\d)\s+)?(WARN|ERROR|FATAL)\s+"
)
RULES = {
    "trap": re.compile(r"\bwasm mod .* stopped its group:|\b(?:native|wasm) mod .*\b(?:panicked|trapped)\b", re.I),
    "mod-load": re.compile(
        r"(?:\b(?:failed|unable|could not|couldn't) to (?:load|open|instantiate|register|initialize|compile) "
        r"(?:the )?(?:(?:native|wasm|content) )?(?:mod\b|module\b|[^ ]+\.hmod\b)"
        r"|\b(?:(?:native|wasm|content) )?mod [^ ]+.*(?:requires |failed to load|failed to initialize|incompatible with|was not loaded|not loaded:))",
        re.I,
    ),
    "data": re.compile(
        r"^Horizon: .*(?:not read:|not loaded:|left out|invalid data file|cannot run and will be skipped|unknown feature reference)"
        r"|\binvalid data file .* skipped:|\b(?:couldn't|could not|failed to) load tag\b|\batlas file skipped:",
        re.I,
    ),
}
KNOWN_RULES = [(name, re.compile(rule), kind) for name, (rule, kind, _) in KNOWN.items()]


def classify(line, *, notices=False):
    prefix = PREFIX.match(line)
    level = (prefix.group(1) or prefix.group(2)) if prefix else None
    message = line[prefix.end():] if prefix else line
    if not message or message[0].isspace():
        return None
    detail = message.removeprefix("Horizon: ")
    for name, pattern, kind in KNOWN_RULES:
        if pattern.match(detail):
            if kind == "notice":
                if level in {"ERROR", "FATAL"}:
                    return "error", name, message
                if not notices:
                    return None
            return kind, name, message
    for kind, pattern in RULES.items():
        if pattern.search(message):
            return kind, None, message
    if level in {"ERROR", "FATAL"} or re.search(r"^thread .* panicked at ", message):
        return "error", None, message
    return None


def scan(path, kinds, contains):
    groups = {}
    opener = gzip.open if path.suffix.lower() == ".gz" else open
    # Runtime smoke checks use the default scan without informational notices.
    notices = kinds is not None and "notice" in kinds
    with opener(path, "rt", encoding="utf-8-sig", errors="replace") as log:
        for number, line in enumerate(log, 1):
            finding = classify(line.rstrip(), notices=notices)
            if finding is None:
                continue
            kind, name, message = finding
            if (kinds and kind not in kinds) or (contains and contains not in message.casefold()):
                continue
            key = (kind, name, None if name else message)
            counts = groups.setdefault(key, [number, 0, message])
            counts[1] += 1
    return groups


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Scan Horizon logs offline. Unacknowledged findings other than notices fail the check."
    )
    parser.add_argument("logs", nargs="*", type=Path, help="Plain or gzip-compressed log files")
    parser.add_argument("--kind", action="append", choices=ACTIONS, help="Restrict to this kind (repeatable)")
    parser.add_argument("--contains", help="Keep diagnostic messages containing this text (case insensitive)")
    parser.add_argument("--allow", action="append", choices=KNOWN, default=[], help="Acknowledge a named finding (repeatable)")
    parser.add_argument("--list-known", action="store_true", help="Show named findings and actions")
    args = parser.parse_args(argv)
    if args.list_known:
        for name, (_, kind, action) in KNOWN.items():
            print(f"{name} ({kind})  {action}")
        return 0
    if not args.logs:
        parser.error("supply at least one log file or use --list-known")
    allowed = {*args.allow, "intentional-biome-tags"}
    failures = acknowledged = notice_count = 0
    unreadable = False
    for path in args.logs:
        try:
            findings = scan(path, args.kind or ACTIONS, args.contains.casefold() if args.contains else None)
        except (OSError, EOFError) as error:
            print(f"{path}  Could not read log: {error}", file=sys.stderr)
            unreadable = True
            continue
        if not findings:
            print(f"{path}  No matching diagnostics")
        for (kind, name, _), (line, count, message) in findings.items():
            label = f"{kind}/{name}" if name else kind
            if kind == "notice":
                notice_count += count
                status, label = "notice", name or kind
            elif name in allowed:
                acknowledged += count
                status = "acknowledged"
            else:
                failures += count
                status = "check"
            action = KNOWN[name][2] if name else ACTIONS[kind]
            print(f"{path}:{line}  [{status} {label}, {count} occurrence(s)] {message}")
            print(f"  {action}")
    notices = f", {notice_count} informational" if notice_count else ""
    print(f"{failures} unacknowledged, {acknowledged} acknowledged{notices} across {len(args.logs)} input(s).")
    return 2 if unreadable else int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
