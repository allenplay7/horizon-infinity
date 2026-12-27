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
EXPERIMENTAL_VERSION = 'version = "0.5.0+infinity.4"'
CURRENT_VERSION = 'version = "0.5.0+infinity.5"'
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


def experimental_source(entries):
    for filename in ("Cargo.toml", "Cargo.lock", "horizon-mod.toml"):
        patch(entries, filename, (PATCHED_VERSION, EXPERIMENTAL_VERSION))
    patch(
        entries, "src/lib.rs",
        ("mod pages;", 'mod pages;\n#[cfg(target_arch = "wasm32")]\nmod recipe_settle;'),
        ("    recipes: Option<RecipeIndex>,",
         '    recipes: Option<RecipeIndex>,\n    #[cfg(target_arch = "wasm32")]\n'
         '    recipe_settle: recipe_settle::Settle,'),
        ("            recipes: None,",
         '            recipes: None,\n            #[cfg(target_arch = "wasm32")]\n'
         '            recipe_settle: recipe_settle::Settle::default(),'),
        ("""    fn tick_work(&mut self, host: &dyn ClientHost) {
        let busy = !self.recipe_work.is_empty();
        self.pump(host, TICK_BUDGET_MS);
        if busy { return; }
        if !self.recipe_work.is_empty() {
            return;
        }""",
         """    fn tick_work(&mut self, host: &dyn ClientHost) -> bool {
        #[cfg(target_arch = "wasm32")]
        {
            let index = self.recipes.get_or_insert_with(|| index::build_recipes(&self.registry));
            if !index.crafting_ready() {
                // This tick either settles, crosses to the host, or decodes one slice.
                return self.recipe_settle.ready_on_tick() && index.advance_crafting(host);
            }
        }
        let busy = !self.recipe_work.is_empty();
        self.pump(host, TICK_BUDGET_MS);
        if busy || !self.recipe_work.is_empty() {
            return false;
        }"""),
        ("            self.queue(Work::TagNames);\n        }\n    }",
         "            self.queue(Work::TagNames);\n        }\n        false\n    }"),
        ("""    if host.local_player().is_some() {
        with_state(|s| s.tick_work(&*host));
    }""",
         """    if host.local_player().is_some()
        && with_state(|s| s.tick_work(&*host)) == Some(true)
    {
        // The oversized host reply has its own tick. The outbox runs next tick.
        return;
    }"""),
        ("""            s.recipes = None;
            s.recipe_work.clear();
            s.pending = None;
            s.tags_filled = false;
            s.close_view();""",
         """            #[cfg(target_arch = "wasm32")]
            {
                // Coalesce join notifications and keep requests waiting for this server's table.
                s.recipe_settle = recipe_settle::Settle::default();
                s.recipes = Some(index::build_recipes(&s.registry));
                s.sort_cache = None;
                s.filter = None;
                s.comp_text = None;
            }
            #[cfg(not(target_arch = "wasm32"))]
            {
                s.recipes = None;
                s.recipe_work.clear();
                s.pending = None;
            }
            s.tags_filled = false;
            s.close_view();"""),
        ("        with_state(|s| s.cheat = Cheat::Off);",
         """        with_state(|s| {
            s.cheat = Cheat::Off;
            #[cfg(target_arch = "wasm32")]
            {
                s.recipe_settle = recipe_settle::Settle::default();
                s.recipes = None;
                s.recipe_work.clear();
                s.pending = None;
                s.sort_cache = None;
                s.filter = None;
                s.comp_text = None;
                s.tags_filled = false;
                s.close_view();
            }
        });"""),
    )
    patch(
        entries, "src/index.rs",
        ("""        #[cfg(target_arch = "wasm32")]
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
        }""",
         """        #[cfg(target_arch = "wasm32")]
        if stage == 0 {
            return None; // Until the client tick publishes the complete crafting table.
        }"""),
        ("    fn raw(&mut self,",
         """    #[cfg(target_arch = "wasm32")]
    pub fn crafting_ready(&self) -> bool {
        self.lazy.raw[0].is_some()
    }

    /// Advances crafting from the client tick. True only after the bulk host read.
    #[cfg(target_arch = "wasm32")]
    pub fn advance_crafting(&mut self, host: &dyn ClientHost) -> bool {
        if let Some(pending) = self.lazy.pending.as_mut() {
            match pending.advance(host) {
                Ok(Some(recipes)) => {
                    self.lazy.raw[0] = Some(recipes);
                    self.lazy.pending = None;
                }
                Ok(None) => {}
                Err(error) => self.crafting_error(error),
            }
            return false;
        }
        match crate::pages::Pending::start(host, RECIPE_STAGES[0]) {
            Ok(pending) => self.lazy.pending = Some(pending),
            Err(error) => self.crafting_error(error),
        }
        true
    }

    #[cfg(target_arch = "wasm32")]
    fn crafting_error(&mut self, error: mod_api::wire::WireError) {
        log::warn!("JEI crafting unavailable until the next recipe update: {error:?}");
        self.lazy.pending = None;
        self.lazy.raw[0] = Some(Default::default());
    }

    fn raw(&mut self,"""),
    )
    patch(entries, "src/pages.rs",
          ("        let begin = host.millis();\n        let mut args",
           '        log::info!("JEI crafting host read starting");\n'
           "        let begin = host.millis();\n        let mut args"))
    entries["src/recipe_settle.rs"] = (HERE / "recipe_settle.rs").read_bytes()


def logout_source(entries):
    for filename in ("Cargo.toml", "Cargo.lock", "horizon-mod.toml"):
        patch(entries, filename, (EXPERIMENTAL_VERSION, CURRENT_VERSION))
    patch(
        entries, "src/lib.rs",
        ("""        // Each world or server is asked again: permission is per server.
        with_state(|s| {
            s.cheat = Cheat::Off;""",
         """        // Discard queued work owned by the connection that is closing.
        if let Ok(mut replies) = INBOX.lock() {
            replies.clear();
        }
        with_state(|s| {
            s.outbox.clear();
            s.cheat = Cheat::Off;"""),
    )


def prepare(stock, destination, *, revision=5):
    if revision not in (3, 4, 5):
        raise ValueError(f'Unsupported JEI revision {revision}')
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
    if revision >= 4:
        experimental_source(entries)
    if revision == 5:
        logout_source(entries)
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
    editions = parser.add_mutually_exclusive_group()
    editions.add_argument("--revision", type=int, choices=(3, 4, 5), default=5,
                          help="Prepare a specific patch revision (default 5)")
    editions.add_argument("--experimental", dest="revision", action="store_const", const=4,
                          help="Alias for --revision 4")
    options = parser.parse_args()
    try:
        prepare(options.stock, options.destination, revision=options.revision)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Prepared JEI 0.5.0+infinity.{options.revision} source.")


if __name__ == "__main__":
    main()
