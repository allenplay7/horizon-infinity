"""Check every recorded Atlas client visit for runtime failures, including retries."""
import argparse
import json
from pathlib import Path
import re
import runpy


SCAN = runpy.run_path(str(Path(__file__).with_name("check-session.py")))["scan"]


def inspect_visit(folder):
    """Inspect a single local visit. Keep paths and raw diagnostics out of the receipt."""
    log = folder / "client.log"
    smoke = json.loads((folder / "smoke.json").read_bytes())
    code = json.loads((folder / "exit.json").read_bytes())["code"]
    text = log.read_text(encoding="utf-8", errors="replace")
    loaded = re.findall(r"Horizon: wasm mods loaded \((\d+)\)", text)
    if len(loaded) != 1 or int(loaded[0]) == 0:
        raise ValueError(f"{folder.name} needs a single client log with a loaded WASM group")
    findings = []
    for (kind, name, _), (line, count, message) in SCAN(log, {"trap", "mod-load", "error"}, None).items():
        if name == "storagedelight-command":
            # This is the known duplicate vanilla command, unrelated to opening the guide.
            continue
        mod = re.search(r"\b(?:wasm|native) mod lib([a-z0-9_]+)\.so\b", message)
        findings.append(dict(kind=kind, line=line, count=count, mod=mod[1] if mod else None,
                             deadline="epoch deadline" in message))
    smoke_ok = smoke["error"] is None and smoke["frames"] > 0
    return dict(exit=code, smoke_ok=smoke_ok, wasm_loaded=int(loaded[0]), findings=findings,
                passed=code == 0 and smoke_ok and not findings)


def check_visits(root):
    # Include interrupted visits missing any of the three files so they fail closed.
    folders = {f.parent for name in ("client.log", "exit.json", "smoke.json")
               for f in root.glob("*/" + name)}
    if not folders:
        raise ValueError("No recorded Atlas client visits")
    return {p.relative_to(root).as_posix(): inspect_visit(p) for p in sorted(folders)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Directory containing only the client test series")
    args = parser.parse_args()
    try:
        visits = check_visits(args.root)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Incomplete client evidence. {error}\n")
    print(json.dumps(visits, indent=2))
    return int(any(not visit["passed"] for visit in visits.values()))


if __name__ == "__main__":
    raise SystemExit(main())
