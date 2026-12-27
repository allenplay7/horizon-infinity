# MIT License
#
# Copyright (c) 2019 McJtyMods
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""Apply the reviewed MIT-licensed RFTools Builder port fix to private source."""

from pathlib import Path
import runpy
from tempfile import TemporaryDirectory


MOD = "rftoolsbuilder"
VERSION = "0.2.39"
STOCK = "f5002343e19811591f147f9322249936bc1f5405eb8d9975caee377949d4f830"
CANDIDATE = "1c2b9e0a332770d8814b756097863ddf87ddf3920ffaf14a396fab01dd24e916"
SUPPORT = Path("src/support.rs")
SOURCE_HASH = runpy.run_path(str(Path(__file__).with_name("check-trial.py")))["source_hash"]

# From the MIT-licensed Horizon RFTools Builder port, github.com/AdLf0208/rftools_builder.
REPLACEMENTS = (
    ("""    let mut collected = false;
    if step == QuarryStep::Harvest {
        if !insert_drops(host, level, builder, cursor, quarry) {
            return QuarryCell::NoRoom;
        }
        collected = true;
    }
    let _ = spend_cost(nbt, spent, cost);
    if !clear_or_replace(host, level, cursor, block_state, quarry.clearing, replace) {
        // The write was refused: put the FE back rather than charge for a cell that did not act.
        *spent = spent.saturating_sub(u64::from(cost));
        set_energy(nbt, energy_of(nbt) + cost);
        return QuarryCell::Skip;
    }
    if collected {
        QuarryCell::Harvested
    } else {
        QuarryCell::Void
    }
""", """    let remove = |host: &mut dyn ServerHost| {
        clear_or_replace(host, level, cursor, block_state, quarry.clearing, replace)
    };
    let result = if step == QuarryStep::Harvest {
        let tool = quarry_tool(host, quarry);
        let Ok(Some(drops)) = level.block_drops(host, cursor, tool.as_ref(), None) else {
            return QuarryCell::NoRoom;
        };
        match harvest_into_outputs(host, level, builder, &drops, remove) {
            Ok(()) => QuarryCell::Harvested,
            Err(refusal) => return refusal,
        }
    } else if remove(host) {
        QuarryCell::Void
    } else {
        return QuarryCell::Skip;
    };
    let _ = spend_cost(nbt, spent, cost);
    result
"""),
    ("""/// Rolls the block's drops at `at` — silk touch, fortune III or plain, with the jar's super
/// harvesting tool — and puts them into the container above the Builder, else below it.
/// Returns whether they all fit; nothing is taken out of the world here.
fn insert_drops(
    host: &mut dyn ServerHost,
    level: LevelRef,
    builder: [i32; 3],
    at: [i32; 3],
    quarry: Quarry,
) -> bool {
    let tool = quarry_tool(host, quarry);
    let Ok(Some(drops)) = level.block_drops(host, at, tool.as_ref(), None) else {
        return false;
    };
    for stack in &drops {
        let resource = ItemResource::of(stack);
        let mut left = stack.count();
        for offset in [1, -1] {
            if left == 0 {
                break;
            }
            let container = [builder[0], builder[1] + offset, builder[2]];
            if !level.is_loaded(host, container) {
                continue;
            }
            let Some(handler) = level.capability(host, &ITEMS, container, None) else {
                continue;
            };
            let went = host
                .transaction(|host, tx| {
                    Ok::<u32, ()>(handler.insert_any(host, tx, &resource, left))
                })
                .unwrap_or(0);
            left = left.saturating_sub(went);
        }
        if left > 0 {
            return false;
        }
    }
    true
}
""", """/// Stage all drops above the Builder, then below, in one storage transaction. A partial
/// insertion or refused block write must leave both output inventories as they were.
fn harvest_into_outputs(
    host: &mut dyn ServerHost,
    level: LevelRef,
    builder: [i32; 3],
    drops: &[ItemStack],
    remove: impl FnOnce(&mut dyn ServerHost) -> bool,
) -> Result<(), QuarryCell> {
    host.transaction(|host, tx| {
        for stack in drops {
            let resource = ItemResource::of(stack);
            let mut left = stack.count();
            for offset in [1, -1] {
                if left == 0 {
                    break;
                }
                let container = [builder[0], builder[1] + offset, builder[2]];
                if !level.is_loaded(host, container) {
                    continue;
                }
                if let Some(handler) = level.capability(host, &ITEMS, container, None) {
                    left = left.saturating_sub(handler.insert_any(host, tx, &resource, left));
                }
            }
            if left > 0 {
                return Err(QuarryCell::NoRoom);
            }
        }
        // Ordinary block writes are not journaled by the storage transaction. Only remove
        // the block once all drops fit, and commit immediately after the write succeeds.
        if !remove(host) {
            return Err(QuarryCell::Skip);
        }
        Ok(())
    })
}
"""),
)


def changed_support(data):
    for original, revised in REPLACEMENTS:
        before = original.encode("utf-8")
        if data.count(before) != 1:
            raise ValueError("Unexpected original RFTools Builder quarry code")
        data = data.replace(before, revised.encode("utf-8"), 1)
    return data


def patch_project(project):
    """Verify and patch only the private 0.2.39 source, preserving any original hardlink."""
    if project.is_symlink() or project.resolve() != project.absolute() or SOURCE_HASH(project) != STOCK:
        raise ValueError("Expected the original RFTools Builder source")
    support = project / SUPPORT
    original = support.read_bytes()
    updated = changed_support(original)
    with TemporaryDirectory(prefix=".workshop-quarry-", dir=project.parent) as temporary:
        scratch = Path(temporary)
        pending, backup = scratch / "pending", scratch / "original"
        pending.write_bytes(updated)
        backup.hardlink_to(support)
        if support.read_bytes() != original:
            raise ValueError("RFTools Builder source changed during staging")
        pending.replace(support)
        try:
            if SOURCE_HASH(project) != CANDIDATE:
                raise ValueError("Patched RFTools Builder source differs from the reviewed digest")
        except BaseException:
            backup.replace(support)
            raise
