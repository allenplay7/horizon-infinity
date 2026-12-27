"""Build the reviewed DimStorage chest fix in a fresh Workshop staging tree."""
# Rust changes below are AGPL-3.0-only, as is the AdLf0208/DimStorage port.
# The original project, source and license remain in the staged native project.
from pathlib import Path
import runpy

SOURCE_HASH = runpy.run_path(str(Path(__file__).with_name("check-trial.py")))["source_hash"]


def repair(text):
    start = text.index("fn push_access(")
    end = text.index("\n}\n", start)
    prefix, body = text[:start], text[start:end]
    baseline = "state.snapshots.insert(uid, state.store.slots(&frequency));"
    if body.count(baseline) != 1:
        raise ValueError("Unexpected DimStorage baseline")
    body = body[:body.index("            // This chest's new snapshot")] + """\
            // Horizon Infinity, 2026-12-27. A snapshot records physical slots.
            state.snapshots.insert(uid, stored_slots(&*host, &current));
""" + body[body.index(baseline) + len(baseline) + 1:]
    start_write = body.index("        let _ = host.transaction(")
    end_write = body.index("        let mut guard = core();", start_write)
    body = body[:start_write] + """\
        // Remote levels are readable but Horizon journals only the current
        // dimension. Keep the old baseline until that chest ticks locally.
        if dimension != host.dimension() {
            continue;
        }
        let Some(data) = entity.data(&*host) else {
            continue;
        };
        if read_frequency(&data) != frequency
            || !matches!(data.get(&"uid".into()), Some(Tag::Long(id)) if *id as u64 == other)
        {
            continue;
        }
        let applied = host.transaction(|host, tx| -> Result<bool, ()> {
            for (slot, stack) in stacks.iter().enumerate() {
                let index = u32::try_from(slot).map_err(|_| ())?;
                entity.set_item_slot(host, tx, index, stack.clone()).map_err(|_| ())?;
            }
            let mut actual = Vec::with_capacity(stacks.len());
            for index in 0..stacks.len() {
                actual.push(entity.item_slot(host, index as u32).map_err(|_| ())?);
            }
            if stored_slots(&*host, &actual) != slots {
                return Err(());
            }
            Ok(true)
        }).unwrap_or(false);
        if !applied {
            continue;
        }
""" + body[end_write:]
    code = prefix + body + text[end:]
    code = code.replace("    chests: HashMap<[i32; 3], LidAnim>,",
                        "    viewers: HashMap<u128, (String, [i32; 3])>,\n    chests: HashMap<[i32; 3], LidAnim>,")
    code = code.replace("            chests: HashMap::new(),",
                        "            viewers: HashMap::new(),\n            chests: HashMap::new(),")
    code = code.replace("state.snapshots.clear();", "state.viewers.clear();\n    state.snapshots.clear();")
    return code + """
// Horizon Infinity, 2026-12-27. Guard the interval before the destination ticks.
pub fn remember_chest(event: &mod_api::PlayerContainerOpenEvent<'_>) {
    let mut guard = core();
    let state = guard.get_or_insert_with(Core::default);
    state.viewers.remove(&event.player);
    if event.menu == MENU && let Some(pos) = event.pos {
        state.viewers.insert(event.player, (event.dimension.to_owned(), pos));
    }
}

pub fn forget_chest(player: u128) {
    if let Some(state) = core().as_mut() {
        state.viewers.remove(&player);
    }
}

pub fn guard_chest(host: &mut dyn ServerHost, event: &mod_api::ContainerClickEvent<'_>) -> Flow {
    if event.window == 0 {
        return Flow::Continue;
    }
    let opened = core().as_ref().and_then(|state| state.viewers.get(&event.player).cloned());
    let Some((dimension, pos)) = opened else {
        return Flow::Continue;
    };
    let Some(entity) = host.level(&dimension).and_then(|level| our_entity(&*host, level, pos)) else {
        return Flow::Cancel;
    };
    let Some(data) = entity.data(&*host) else {
        return Flow::Cancel;
    };
    let frequency = read_frequency(&data);
    let mut current = Vec::with_capacity(SLOTS);
    for index in 0..SLOTS {
        let Ok(slot) = entity.item_slot(host, index as u32) else {
            return Flow::Cancel;
        };
        current.push(slot);
    }
    let seen = stored_slots(&*host, &current);
    if core().as_ref().is_some_and(|state| state.store.slots(&frequency) == seen) {
        Flow::Continue
    } else {
        Flow::Cancel
    }
}
"""


def hooks(text):
    anchor = "impl Hooks for Mod {\n"
    if text.count(anchor) != 1:
        raise ValueError("Unexpected DimStorage mod hooks")
    return text.replace(anchor, anchor + """\
    // Horizon Infinity, 2026-12-27. Verify block menus before the engine moves stacks.
    fn player_container_open(
        &self,
        _host: &mut dyn ServerHost,
        event: &mut mod_api::PlayerContainerOpenEvent<'_>,
    ) {
        support::remember_chest(event);
    }

    fn player_container_close(
        &self,
        _host: &mut dyn ServerHost,
        event: &mut mod_api::PlayerContainerCloseEvent<'_>,
    ) {
        support::forget_chest(event.player);
    }

    fn container_click(
        &self,
        host: &mut dyn ServerHost,
        event: &mut mod_api::ContainerClickEvent<'_>,
    ) -> Flow {
        support::guard_chest(host, event)
    }

""")


def install(source, pin):
    if SOURCE_HASH(source) != pin["original"]:
        raise ValueError("Unexpected base DimStorage source")
    path = source / "src/support.rs"
    path.write_bytes(repair(path.read_text(encoding="utf8")).encode())
    entry = source / "src/lib.rs"
    entry.write_bytes(hooks(entry.read_text(encoding="utf8")).encode())
    if SOURCE_HASH(source) != pin["source"]:
        raise ValueError("Unexpected repaired DimStorage source")
