"""Prepare the reviewed JEI source patch from the pinned stock archive."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
STOCK_NAME = "jei_horizon-0.5.0.hmod"
STOCK_SHA256 = "588612bdddc31559874a7185d1e8307321382437adbe104dd18fa4c557dd306b"
STOCK = HERE.parents[1] / ".cache" / STOCK_NAME
VERSION = 'version = "0.5.0"'
PATCHED_VERSION = 'version = "0.5.0+infinity.3"'
SOURCE_FILES = {"Cargo.lock", "Cargo.toml", "horizon-mod.toml", "LICENSE", "README.md", "icon.png"}


def replace_once(text, old, new, filename):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected source anchor in {filename}")
    return text.replace(old, new, 1)


def patch(entries, filename, *edits):
    text = entries[filename].decode("utf-8")
    for old, new in edits:
        text = replace_once(text, old, new, filename)
    entries[filename] = text.encode("utf-8")


def source_entries(stock):
    data = stock.read_bytes()
    if sha256(data).hexdigest() != STOCK_SHA256:
        raise ValueError("Stock JEI archive differs from the reviewed SHA-256")
    with ZipFile(BytesIO(data)) as archive:
        entries = {
            name: archive.read(name)
            for name in archive.namelist()
            if name in SOURCE_FILES or name.startswith(("src/", "assets/", "README_"))
        }
    if not SOURCE_FILES <= entries.keys():
        raise ValueError("Stock JEI archive is missing rebuild inputs")
    return entries


def prepare(stock, destination):
    entries = source_entries(stock)
    patch(
        entries, "Cargo.toml",
        (VERSION, PATCHED_VERSION),
        ("[dependencies]", '[dependencies]\nlog = "0.4"'),
    )
    patch(
        entries, "Cargo.lock",
        ('name = "jei-horizon"\n' + VERSION + '\ndependencies = [\n "horizon-mod-api",\n]',
         'name = "jei-horizon"\n' + PATCHED_VERSION + '\ndependencies = [\n "horizon-mod-api",\n "log",\n]'),
    )
    manifest, section, _ = entries["horizon-mod.toml"].decode("utf-8").partition("[wasm]")
    if not section:
        raise ValueError("Expected the stock generated WASM manifest section")
    entries["horizon-mod.toml"] = replace_once(
        manifest, VERSION, PATCHED_VERSION, "horizon-mod.toml",
    ).encode("utf-8")
    patch(
        entries, "src/lib.rs",
        ("mod index;", 'mod index;\n#[cfg(target_arch = "wasm32")]\nmod pages;'),
        ("        self.pump(host, TICK_BUDGET_MS);",
         """        let busy = !self.recipe_work.is_empty();
        self.pump(host, TICK_BUDGET_MS);
        if busy { return; }"""),
    )
    patch(
        entries, "src/index.rs",
        ("pub struct Lazy {", """pub struct Lazy {
    #[cfg(target_arch = "wasm32")]
    pending: Option<crate::pages::Pending>,"""),
        ("                self.lazy.raw[s] = Some(host.recipes_of_type(RECIPE_STAGES[s]));",
         "                let _ = self.raw(&mut Clock { host, deadline: u64::MAX, worked: false }, s);"),
        ("        let l = clk.host.recipes_of_type(RECIPE_STAGES[stage]);",
         """        #[cfg(target_arch = "wasm32")]
        if stage == 0 {
            clk.did();
            if self.lazy.pending.is_none() {
                self.lazy.pending = Some(crate::pages::Pending::start(clk.host, RECIPE_STAGES[stage])
                    .expect("invalid crafting reply"));
                return None;
            }
            let l = self.lazy.pending.as_mut()?.advance(clk.host).expect("invalid crafting list")?;
            self.lazy.pending = None;
            self.lazy.raw[stage] = Some(l.clone());
            return Some(l);
        }
        let l = clk.host.recipes_of_type(RECIPE_STAGES[stage]);"""),
    )
    entries["src/pages.rs"] = (HERE / "pages.rs").read_bytes()
    destination.mkdir()
    for name, content in entries.items():
        path = destination.joinpath(*PurePosixPath(name).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="A new directory under an existing parent")
    parser.add_argument("--stock", type=Path, default=STOCK, help="Local copy of the exact stock archive")
    options = parser.parse_args()
    try:
        prepare(options.stock, options.destination)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print("Prepared JEI 0.5.0+infinity.3 source.")


if __name__ == "__main__":
    main()
