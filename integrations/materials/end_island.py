"""Check for a necessary block shared by all 41 Better End Island templates."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from horizon_chunks import chunks, decode, world_seed, _NBT, _inflate


BRICK = "minecraft:end_stone_bricks"


def templates(path):
    lock = Path(__file__).resolve().parents[2] / "pack/workshop-outlands.json"
    pin = json.loads(lock.read_bytes())["client"]["betterendisland"]
    if sha256(path.read_bytes()).hexdigest() != pin:
        raise ValueError("Unexpected Better End Island version")
    counts = {}
    with ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.startswith("data/betterendisland/structure/") or not name.endswith(".nbt"):
                continue
            template = _NBT(_inflate(archive.read(name), 1)).root()
            palette = [entry["Name"] for entry in template["palette"]]
            counts[Path(name).stem] = sum(palette[b["state"]] == BRICK for b in template["blocks"])
    if len(counts) != 41 or not all(counts.values()):
        raise ValueError("Review the template marker before using this check")
    return {"sha256": pin, "template_bricks": dict(sorted(counts.items()))}


def central_end(world):
    expected = {(x, z) for x in range(-4, 5) for z in range(-4, 5)}
    bricks = 0
    for key, raw in chunks(world, "the_end"):
        if key not in expected:
            continue
        data = decode(raw)
        if data is None or data[:2] != key or set(data[2]) != set(range(24)):
            raise ValueError(f"Incomplete End chunk {key}")
        expected.remove(key)
        bricks += sum(section["block_states"].count(BRICK) for section in data[2].values())
    if expected:
        raise ValueError(f"Missing {len(expected)} central End chunks")
    return {"seed": world_seed(world), "chunks": 81, "end_stone_bricks": bricks}


def survey(archive, solo, server):
    if solo.samefile(server):
        raise ValueError("Expected two different worlds")
    info = templates(archive)
    info["solo"], info["server"] = central_end(solo), central_end(server)
    if info["solo"]["seed"] != info["server"]["seed"]:
        raise ValueError("World seeds differ")
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("archive", "solo", "server"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(survey(args.archive, args.solo, args.server), indent=2))
