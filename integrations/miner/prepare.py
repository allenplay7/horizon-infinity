"""Prepare the matched Outlands Core and Miner projects from pinned downloads."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
SDK = "0342a42bd8279d6d5ba4b06ef6f3271b797f5667"
OLD = "fe2aeab55844548807f4d4569ef6d4eae54906b1"
CORE = "infinity_nexus_core"
MINER = "infinity_nexus_miner"
PINS = {
    CORE: ("1.0.1", "2f775284a3f2f28e41c67b5f29972a7813386c29b02d724d2b549f93cbd464ce"),
    MINER: ("1.0.2", "59d334a91c88655aedc973a0ba64e68c81529b0e491d291437107435593feac4"),
}


def sources(stock, key):
    version, digest = PINS[key]
    original = stock.read_bytes()
    if sha256(original).hexdigest() != digest:
        raise ValueError(f"Unexpected {key} archive")
    with ZipFile(BytesIO(original)) as archive:
        files = {name: archive.read(name) for name in archive.namelist() if name not in {"mod.wasm", "uses.json"}}

    def replace(name, before, after):
        if files[name].count(before.encode()) != 1:
            raise ValueError(f"Unexpected {name} in {key}")
        files[name] = files[name].replace(before.encode(), after.encode())

    files["horizon-mod.toml"] = files["horizon-mod.toml"].partition(b"[wasm]")[0]
    replace("Cargo.toml", OLD, SDK)
    for mod, (old, _) in PINS.items():
        anchor = f'name = "mod-{mod}"\nversion = "{old}"'
        if anchor.encode() in files["Cargo.lock"]:
            replace("Cargo.lock", anchor, anchor.replace(old, old + "+infinity.1"))
    for name in ("Cargo.toml", "horizon-mod.toml"):
        replace(name, f'version = "{version}"', f'version = "{version}+infinity.1"')
    if key == MINER:
        name = "src/lib.rs"
        text = files[name].decode()
        replace(name, text[text.index("/// 1.7.10"):text.index("#[derive(Default)]\nstruct Mod;")], "")
        replace(name, text[text.index("    /// Bloco quebrado"):text.index("    fn player_destroyed_block")],
                "    // Horizon already spills the machine inventory. Keep the Data Core hook.\n")
        replace(name, "        drop_machine_inventory(host, event);\n", "")
        for unused in ("ItemStack, ", "LegacyRandom, ", "RandomSource, ", "Tag, "):
            replace(name, unused, "")
        name = "src/structure.rs"
        text = files[name].decode()
        replace(name, text[text.index("/// `MinerTierStructure.isStructureBlock`"):text.index("fn structure_positions")], "")
        replace(name, "if !is_air_id(id.as_deref()) && !is_structure_block(&*host, state) {",
                "if !is_air_id(id.as_deref()) && id.as_deref() != Some(content::STRUCTURAL_BLOCK) {")
        replace(name, "    let mut complete = true;", """    // A partial tier upgrade must never consume blocks or overwrite the old frame.
    let ready = handler.get_item(items, STRUCTURE_SLOT)
        .is_some_and(|stack| stack.item() == required_item && stack.count() as usize >= missing.len());
    if !ready {
        infinity_nexus_core::release_handler(handler);
        return false;
    }
    let mut complete = true;""")
    return files


def prepare(cache, dest):
    projects = {key: sources(cache / f"{key}.hmod", key) for key in PINS}
    dest.mkdir()
    for key, files in projects.items():
        for name, payload in files.items():
            path = dest / key / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache")
    args = parser.parse_args()
    prepare(args.cache, args.dest)
