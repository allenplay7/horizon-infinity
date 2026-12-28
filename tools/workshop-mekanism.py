"""Verify the local Workshop Mekanism option and manage its startup setting."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import tomllib
from typing import NamedTuple
from zipfile import ZipFile


TOOLS = Path(__file__).resolve().parent
TRIAL = runpy.run_path(str(TOOLS / "trial-sources.py"))
CHECK = runpy.run_path(str(TOOLS / "check-trial.py"))

MOD = "mekanism"
VERSION = "0.4.0+hz.0342a42"
STOCK = "144752ff30927278067a8a568f687ff81acd017d5a54156a7c91456e5355ed9a"
CANDIDATE = "ea5cf2424e596ca82d43150bc48d3def519c1440e2ebe0be68b369ef7dcc633d"
ARCHIVE_SHA256 = "9a90468264b8b8c111f80c85c34d3cb921500d44dc42a9f111e5e5836f3a7cc3"
USES_SHA256 = "408a23a37fdcaaf6cf188fca868c5acf1a1b8071f01bae9e3da92d7c8ce61aaa"
ARCHIVE_SIZE = 862822

KEY = "maxUpgradeMultiplier"
CONFIG = Path(MOD) / "upgrades.json"
CONFIG_BYTES = b'{"maxUpgradeMultiplier":16}\n'
DEFAULT = 10
ATM10 = 16
SOLO_WORLD = "InfinityHarvest"


class UpgradeSetting(NamedTuple):
    multiplier: int
    source: str
    path: Path | None


def _ordinary(path):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)() or path.resolve() != path:
        raise ValueError(f"Unexpected redirected Mekanism path: {path}")


def verify_source(project):
    """Return the verified candidate compiler source hash, checking SDK usage too."""
    project = Path(project).absolute()
    _ordinary(project)
    _ordinary(project / "uses.json")
    if not project.is_dir() or not (project / "uses.json").is_file():
        raise ValueError("Expected a Mekanism source directory with a reviewed SDK usage report")
    digest = CHECK["source_hash"](project, {"source_sha256": CANDIDATE, "uses_sha256": USES_SHA256})
    manifest = tomllib.loads((project / "horizon-mod.toml").read_text(encoding="utf-8"))
    if manifest.keys() & {"wasm", "jar"}:
        raise ValueError("Expected a native-only Mekanism manifest")
    return digest


def verify_archive(archive):
    path = Path(archive).absolute()
    _ordinary(path)
    if not path.is_file():
        raise ValueError("Expected a local Mekanism archive")
    with path.open("rb") as stream:
        data = stream.read(ARCHIVE_SIZE + 1)
    if len(data) != ARCHIVE_SIZE or sha256(data).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Mekanism archive SHA-256 or size differs from the reviewed input")
    return data


def stage_project(archive, destination):
    """Verify and publish the local archive into a new directory under a private staging parent."""
    archive = Path(archive).absolute()
    destination = Path(destination).absolute()
    for path in (archive, destination.parent, destination):
        _ordinary(path)
    if destination.exists():
        raise FileExistsError(destination)
    if not destination.parent.is_dir() or not archive.is_file():
        raise ValueError("Expected a local Mekanism archive and an existing staging parent")
    data = verify_archive(archive)

    target, pins = CHECK["native_pins"](foundry_jei=True)
    if pins[MOD]["version"] != VERSION:
        raise ValueError("Unexpected Workshop Mekanism version pin")
    entry = {"version": VERSION, "side": "both", "license": "MIT", "dependencies": {},
             "incompatible": {}, "native": {"mixins": target["mixins"]}}
    with TemporaryDirectory(prefix=".workshop-mek-", dir=destination.parent) as temporary:
        project = Path(temporary) / MOD
        with ZipFile(BytesIO(data)) as package:
            TRIAL["unpack"](package, project, MOD, entry, target)
        verify_source(project)
        _ordinary(destination)
        if destination.exists():
            raise FileExistsError(destination)
        project.rename(destination)
    return destination


def _world_name(name):
    if (not isinstance(name, str) or not name or name != name.rstrip(". ")
            or any(ord(char) < 32 or char in '/\\:<>|"*?' for char in name)
            or TRIAL["WINDOWS_DEVICES"].fullmatch(name.split(".")[0])):
        raise ValueError("Invalid Workshop world name")
    return name


def _config_path(root, directories):
    path = root
    for folder in (*directories, CONFIG.parent):
        path /= folder
        _ordinary(path)
        if path.exists() and not path.is_dir():
            raise ValueError(f"Expected a Mekanism config directory: {path}")
    path /= CONFIG.name
    _ordinary(path)
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a Mekanism config file: {path}")
    return path


def _unique_object(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate Mekanism config field")
    return data


def _read_multiplier(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    if (not isinstance(data, dict) or data.keys() != {KEY} or type(data[KEY]) is not int
            or not 1 <= data[KEY] <= ATM10):
        raise ValueError(f"Expected only an integer {KEY} from 1 to {ATM10}: {path}")
    return data[KEY]


def resolve_config(profile, *, server=False, world=None):
    """Read the candidate port's effective setting for a stopped server or solo world.

    Dedicated mode uses the world name in server.toml. Solo mode uses InfinityHarvest
    unless a world name is supplied. Missing files mean the port's default of 10.
    Existing malformed, ambiguous or redirected input raises an error.
    """
    profile = Path(profile).absolute()
    _ordinary(profile)
    if not profile.is_dir():
        raise ValueError("Expected an existing Workshop profile directory")
    if server:
        if world is not None:
            raise ValueError("Dedicated Workshop world selection comes from server.toml")
        path = profile / "server.toml"
        _ordinary(path)
        settings = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        section = settings.get("world", {})
        world = section.get("name") if isinstance(section, dict) else None
        override = (_world_name(world), "serverconfig")
    else:
        override = ("saves", _world_name(SOLO_WORLD if world is None else world), "serverconfig")
    for source, directories in (("world", override), ("profile", ("config",))):
        found = _config_path(profile, directories)
        if found.is_file():
            return UpgradeSetting(_read_multiplier(found), source, found)
    return UpgradeSetting(DEFAULT, "default", None)


def plan_fallback(profile, *, server=False, world=None):
    """Return a missing config path to create with CONFIG_BYTES, or None if already at 16.

    Explicit settings take precedence and are preserved. A conflicting effective setting
    raises before any write. Use this in a repair transaction with an exclusive create.
    """
    current = resolve_config(profile, server=server, world=world)
    if current.multiplier == ATM10:
        return None
    if current.path is not None:
        raise ValueError(f"Existing Mekanism multiplier is {current.multiplier}: {current.path}")
    return Path(profile).absolute() / "config" / CONFIG


def seed_fallback(profile, *, server=False, world=None):
    """Create the missing profile fallback for an unpublished, stopped profile."""
    path = plan_fallback(profile, server=server, world=world)
    if path is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".workshop-mek-", dir=path.parent) as temporary:
        pending = Path(temporary) / path.name
        pending.write_bytes(CONFIG_BYTES)
        _ordinary(path)
        path.hardlink_to(pending)
    return path
