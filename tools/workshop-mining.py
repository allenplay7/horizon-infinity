"""Pin and plan an offline, paired Workshop mining trial. No launcher or world writes."""

from hashlib import sha256
import json
from pathlib import Path


KEYS = ("ae2_horizon", "gearbox_veinminer", "autopickup")
AE2 = KEYS[0]
PICKUP = KEYS[-1]
PINS = json.loads((Path(__file__).resolve().parents[1] / "pack/workshop-mining.json").read_bytes())
BACKUP = ".mining-originals"


def active(record):
    return record["client"].get(AE2) == PINS[AE2]["sha256"]


def trial_pins(*, legacy=False):
    if legacy:
        return PINS | {PICKUP: PINS[PICKUP] | PINS[PICKUP]["legacy"]}
    return PINS


def installed_pins(record):
    """Select a reviewed edition only when the entire pair matches."""
    for legacy in (False, True):
        pins = trial_pins(legacy=legacy)
        if all(record[side].get(key) == pins[key]["sha256"]
               for side in ("client", "server") for key in KEYS):
            return pins
    raise ValueError("Unexpected mining trial pair. Both sides must use the same reviewed edition.")


def apply_pins(pins, ae2, *, edition=None):
    """Replace the expected stock set as a unit. Final equality checks both profiles."""
    edition = PINS if edition is None else edition
    if set(edition) != set(KEYS) or edition[AE2]["original"] != ae2["sha256"]:
        raise ValueError("Unexpected Workshop mining trial base")
    for side in ("client", "server"):
        for key, pin in edition.items():
            if pins[side][key] != pin["original"]:
                raise ValueError(f"Unexpected mining trial input for {key}")
            pins[side][key] = pin["sha256"]


def checked_bytes(path, expected, ordinary):
    ordinary(path)
    if not path.is_file():
        raise ValueError(f"Missing mining archive: {path}")
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected mining archive: {path}")
    return data


def previous(folder, controls, ordinary):
    """Select the original AE2 version from a complete, hash-named backup set."""
    ordinary(folder)
    if not folder.is_dir():
        raise ValueError(f"Missing mining trial originals: {folder}")
    names = {item.name for item in folder.iterdir()}
    stock = {key: PINS[key]["original"] for key in KEYS}
    for originals in (stock, stock | {AE2: controls}):
        if names == {digest + ".hmod" for digest in originals.values()}:
            return {key: checked_bytes(folder / (digest + ".hmod"), digest, ordinary)
                    for key, digest in originals.items()}
    raise ValueError(f"Unexpected contents in mining trial originals: {folder}")


def plan(root, home, record, controls, supplied, ordinary):
    """Return (path -> prior hash and new bytes, receipt changes). None means restore."""
    installed = active(record)
    edition = installed_pins(record) if installed else PINS
    folder = root / BACKUP
    ordinary(folder)
    saved = previous(folder, controls, ordinary) if installed else None
    if not installed and folder.exists():
        raise ValueError(f"Inspect existing mining trial originals before continuing: {folder}")
    if supplied is not None:
        if installed and edition != PINS:
            raise ValueError("Use --restore-mining before switching the legacy Workshop mining trial")
        target = {key: checked_bytes(Path(path).absolute(), PINS[key]["sha256"], ordinary)
                  for key, path in zip(KEYS, supplied, strict=True)}
    else:
        target = saved

    files, updates = {}, []
    for key in KEYS:
        pin = edition[key]
        name = pin["file"]
        if Path(name).name != name or not name.endswith(".hmod"):
            raise ValueError(f"Unexpected Workshop mining filename: {name}")
        before = record["client"][key]
        allowed = {pin["sha256"]} if installed else {pin["original"]}
        if key == AE2 and not installed:
            allowed.add(controls)
        if before not in allowed or record["server"][key] != before:
            raise ValueError(f"Unexpected mining trial pair for {key}")
        for side, profile in (("client", home), ("server", root / "server")):
            path = profile / "horizon-mods" / name
            checked_bytes(path, before, ordinary)
            if installed != (supplied is not None):
                files[path] = before, target[key]
                updates.append(((side, key), before, sha256(target[key]).hexdigest()))
    return files, updates


def finish(root, scratch, files, originals, controls, ordinary, *, restoring):
    """Commit or retire one offline rollback set only after both profiles pass verification."""
    folder = root / BACKUP
    staged = scratch / "mining-originals"
    ordinary(folder)
    if restoring:
        saved = previous(folder, controls, ordinary)
        if {content for _, content in files.values()} != set(saved.values()):
            raise ValueError("Mining trial originals changed during restoration")
        folder.rename(staged)
    else:
        staged.mkdir()
        for path, (digest, _) in files.items():
            backup = staged / (digest + ".hmod")
            if not backup.exists():
                backup.write_bytes(originals[path])
        previous(staged, controls, ordinary)
        if folder.exists():
            raise ValueError("Mining backup appeared during repair")
        staged.rename(folder)
