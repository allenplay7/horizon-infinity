"""Stage the exact Workshop native sources with ATM10's one-seed harvest setting."""

import argparse
import os
from pathlib import Path
import runpy
import shutil
from tempfile import TemporaryDirectory


REPAIR = runpy.run_path(str(Path(__file__).with_name("repair-workshop.py")))
WORKSHOP = REPAIR["WORKSHOP"]
ORDINARY = WORKSHOP["PAIR"]["ordinary"]
VERIFY = REPAIR["verify_sources"]
SEEDS = runpy.run_path(str(Path(__file__).with_name("workshop-seeds.py")))
MOD, VERSION, STOCK, CANDIDATE = (SEEDS[key] for key in ("MOD", "VERSION", "STOCK", "CANDIDATE"))
RUNTIME = Path(MOD) / SEEDS["RUNTIME"]
BEFORE, AFTER = SEEDS["BEFORE"], SEEDS["AFTER"]


def publish(staged, destination):
    """Reserve a new directory without replacing any existing destination."""
    destination.mkdir()
    moved = []
    try:
        for project in sorted(staged.iterdir()):
            target = destination / project.name
            project.rename(target)
            moved.append((target, project))
    except BaseException:
        for target, project in reversed(moved):
            target.rename(project)
        destination.rmdir()
        raise


def stage(source, destination):
    source = Path(os.path.abspath(source))
    destination = Path(os.path.abspath(destination))
    ORDINARY(destination.parent)
    if destination.is_relative_to(source):
        raise ValueError("Use a new destination outside the source tree")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Destination already exists: {destination}")

    stock = WORKSHOP["projects"]()
    if len(stock) != 33 or stock.get(MOD) != {"version": VERSION, "sha256": STOCK}:
        raise ValueError("Expected the 33 reviewed Workshop projects and original Mystical Agriculture pin")
    VERIFY(source, stock)
    expected = stock | {MOD: {"version": VERSION, "sha256": CANDIDATE}}

    with TemporaryDirectory(prefix=".workshop-seeds-", dir=destination.parent) as temporary:
        tree = Path(temporary) / "native-source"
        # Keep the candidate independent so future source edits stay in the private tree.
        shutil.copytree(source, tree, symlinks=True)
        runtime = tree / RUNTIME
        ORDINARY(runtime)
        runtime.write_bytes(SEEDS["changed_runtime"](runtime.read_bytes()))
        VERIFY(tree, expected)
        publish(tree, destination)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="verified current Workshop native-source tree")
    parser.add_argument("destination", type=Path, help="new private build source directory")
    args = parser.parse_args(argv)
    try:
        stage(args.source, args.destination)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Workshop source staging refused: {error}\n")
    print(f"Staged 33 Workshop projects in {args.destination}.")
    print(f"Mystical Agriculture {VERSION} source SHA-256 {CANDIDATE}")


if __name__ == "__main__":
    main()
