"""Prepare the Outlands Refined Storage compatibility build from the reviewed download."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
STOCK = HERE.parents[2] / ".cache/refined_storage_horizon-2.1.9.hmod"
SHA256 = "c9c813cb985800a0c646ff717458e7e3066d55a867ef338c2f1e26bc862edfcd"
VERSION = "2.1.9+infinity.3"
SDK = "0342a42bd8279d6d5ba4b06ef6f3271b797f5667"


def sources(stock):
    original = stock.read_bytes()
    if sha256(original).hexdigest() != SHA256:
        raise ValueError("Unexpected Refined Storage release")
    with ZipFile(BytesIO(original)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()
                 if name not in {"mod.wasm", "uses.json"}}

    def replace(name, before, after):
        if files[name].count(before.encode()) != 1:
            raise ValueError(f"Unexpected rebuild input in {name}")
        files[name] = files[name].replace(before.encode(), after.encode())

    files["horizon-mod.toml"] = files["horizon-mod.toml"].partition(b"[wasm]")[0]
    for name in ("horizon-mod.toml", "Cargo.toml", "Cargo.lock"):
        replace(name, 'version = "2.1.9"', f'version = "{VERSION}"')
    replace("Cargo.toml", "c666da0ce8ba97d5542e9d321d40f9df10455e29", SDK)
    replace("src/lib.rs", """/// SDK c666da0: screen slots carry a `ScreenSlot` instead of a bare position.
pub(crate) fn slots_of(v: Vec<Option<[f32; 2]>>) -> Vec<Option<ScreenSlot>> {
    v.into_iter().map(|p| p.map(|position| ScreenSlot { position, ..Default::default() })).collect()
}""", """/// Horizon 0342a42 keeps slot positions in the original order.
pub(crate) fn slots_of(v: Vec<Option<[f32; 2]>>) -> Vec<Option<[f32; 2]>> { v }""")
    replace("src/rsextra.rs", "fn neighbor_changed(&self, level: &mut dyn LevelWriteHost,",
            "fn neighbor_changed(&self, level: &mut dyn LevelTicksHost,")
    anchor = "impl BlockEntityPart for Controller {"
    replace("src/autocraft.rs", anchor, anchor + "\n" + (HERE / "feed.rs").read_text(encoding="utf-8"))
    # Replace both copies of the extract-then-return sequence in the pinned archive.
    for name, indent, end, call in (
        ("src/red.rs", " " * 8, "left -= put.min(left);",
         "let put = almacen::import_slot(host, level, sources, &cap, i, &r, n);"),
        ("src/almacen.rs", " " * 16, "moves -= 1;",
         "if import_slot(host, level, sources, &cap, i, &r, n) == 0 { continue; }"),
    ):
        text = files[name].decode()
        extract = text.index("let got = host.transaction(|h, tx| Ok::<u32, ()>(cap.extract(")
        start = text.rindex(indent + "let Some(proto) = r.to_stack(1)", 0, extract)
        stop = text.index(indent + end, extract)
        replace(name, text[start:stop], indent + call + "\n")
    files["src/almacen.rs"] += b"\n" + (HERE / "import.rs").read_text(encoding="utf-8").encode()
    return files


def prepare(stock, destination):
    files = sources(stock)
    destination.mkdir()
    for name, payload in files.items():
        file = destination / name
        file.parent.mkdir(parents=True, exist_ok=True)
        with file.open("xb") as stream:
            stream.write(payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--stock", type=Path, default=STOCK)
    args = parser.parse_args()
    prepare(args.stock, args.destination)
