"""Stage three optional cross-version experiments once, separately from a release."""
from pathlib import Path
import argparse
import json
import runpy
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
expand = runpy.run_path(str(root / "tools/expand.py"))


def stage(output):
    if output.exists() or output.is_symlink():
        raise FileExistsError("Use a new overlay path. Reuse the old overlay if already verified.")
    pins = json.loads((root / "pack/field-trial.json").read_bytes())
    registry = json.loads((root / "database/horizon-ports.json").read_bytes())
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        folder = Path(scratch) / "overlay"
        folder.mkdir()
        for key, pin in pins.items():
            name = expand["download_name"](pin["url"])
            if name != pin["file"] or registry[key]["kind"] != "mod" or not any(
                all(release.get(k) == pin[k] for k in ("version", "game", "url", "sha256", "size"))
                for release in registry[key]["versions"]
            ):
                raise ValueError(f"Unlisted archive for {key}")
            destination = folder / name
            subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https", "-fsSL", "--retry",
                            "2", pin["url"], "-o", str(destination)], check=True)
            expand["inspect"](destination, key, pin)
            print(key, pin["version"], "published for", pin["game"])
        folder.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    stage(parser.parse_args().output)

