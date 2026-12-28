# Block XP in AutoPickup

The [Workshop ore tests](../veinminer/README.md#diamond-ore-and-experience) cover this server-side trial with the paired Vein Miner change. The installer still uses AutoPickup 1.4.21.

The original listener puts experience in a player's queue before Horizon checks the block drops rule. With the rule off and both pickup options on, a single deepslate diamond ore awarded six XP and no diamonds. With those settings off it gave nothing.

The [patch](block-xp.patch) leaves experience in the block drop event. Horizon can clear it before spawning an orb. AutoPickup already handles emitted orbs in `orb_joins`, where it checks the owner and the player's Block XP preference. This preserves the existing delayed award and leaves the item handler alone. The SDK pin moves to the same build as Workshop.

## Two miners in the same area

The [two-player baseline](../../tests/workshop-mining-pair.json) used AutoPickup `1.4.21+infinity.1` and Vein Miner `0.1.3+infinity.2`. The test host supplied two rows of ores and two diamond picks. Both Survival clients started mining together from opposite sides. Each row had three stone and three deepslate ores.

The diamond miner received all six diamonds and all six emeralds in the first run. The other player received no items. Each pick took six damage. Their XP totals rose by 33 and 30, matching their individual mining messages. A repeat split the drops correctly. When both miners targeted one continuous diamond vein, the winner received 12 diamonds, 59 XP and 12 wear. The other pick took no damage.

AutoPickup previously matched a merged stack to the first nearby mining area. These areas overlap by the edges of adjacent blocks. The [second patch](mining-pair.patch) looks up the actual block containing the drop before falling back to the wider area. Explicit drop announcements and clicked-block records still take priority.

### Nearby XP orbs

A separate test put a tagged orb worth 62 XP inside the emerald ore. The host froze the simulation and stepped it once before both players mined. The diamond miner used Silk Touch for zero XP. The emerald miner earned 31 XP. Clumps combined it with the original orb before AutoPickup saw a new orb. The tagged orb kept its UUID and grew to 93 XP. When simulation resumed the diamond miner picked up all 93.

The second patch runs before Clumps on a proposed merge involving a newly emitted orb. When the existing orb overlaps an eligible block award from this tick, the new orb gets a separate spawn event. AutoPickup can check its owner there. Two already spawned orbs can still merge.

### What changed in the second build

With AutoPickup `1.4.21+infinity.2`, the diamond and emerald miners each received six gems in all four ordinary runs. Their XP matched their individual Vein Miner messages. The shared vein gave 12 diamonds, 66 XP and 12 wear to one player, with none to the other. Disabling block drops gave neither player any items or XP. [Recorded results](../../tests/workshop-mining-owners.json) · [Replay checks](../../tests/test_workshop_mining_owners.py)

| Tagged orb trial | XP in orb before and after mining | Diamond miner received | Emerald miner received |
| --- | --- | ---: | ---: |
| First build, automatic XP on | 62 → 93 | 93 | 0 |
| Second build, automatic XP on | 62 → 62 | 62 | 35 |
| Second build, automatic XP off for the emerald miner | 62 → 99 | 99 | 0 |

The diamond miner picked up the ground orb after the simulation resumed. Turning off Block XP leaves XP available to nearby players. The merge hook provides no source position for incoming awards. The patch uses the existing orb’s bounds and up to 256 recent block records. A separate award at the same place and time can also be kept apart. These runs cover two clients with overlapping requests. They do not establish behavior on large servers.

### Two loaded Crafting Units

On the same build, the host copied two earlier paused orders into adjacent detached Crafting Units. One held 13 logs and 12 planks. The other held 12 logs and 16 planks. These copies tested drop handling independently of live order creation.

With one free inventory slot and automatic pickup enabled, one unit broke and the second order stayed paused. With two free slots, both units went to the miner. Breaking a loaded unit cancels its remaining work and preserves its materials. After replacement the two units still held their own materials. With automatic pickup off and both units on the ground, the visitor stood directly on both after the pickup delay expired. Only the miner could collect them. Hoppers and hopper minecarts can still take targeted drops.

[Five mining trials](../../tests/workshop-mining-jobs.json) · [Job and inventory checks](../../tests/test_workshop_mining_jobs.py)

## Build from source

Use a clean checkout of [Lukarbonite/AutoPickup at 9d61cc9](https://github.com/Lukarbonite/AutoPickup/tree/9d61cc9145d2ec675a8d52500f702b72b4e0aec1/horizon) with LF endings. The release tag for the Java mod lacks the Horizon folder. From the repository root with Horizon SDK 0342a42 and the Rust 1.99.1 toolchain available, run

```powershell
git -c core.autocrlf=false apply --directory=horizon PATH_TO/block-xp.patch
# For the two-miner trial, also apply this patch before building.
git -c core.autocrlf=false apply --directory=horizon PATH_TO/mining-pair.patch
Set-Location horizon
cargo test --locked --lib --offline
cargo horizon-mod build --wasm
cargo horizon-mod check target/horizon-mod/autopickup.hmod
```

The [paired trial](../../docs/workshop-mining.md#reproduce-the-source-inputs) has a separate tool to recreate its exact source inputs. Eleven unchanged text files used CRLF. An all-LF checkout changes the archive hash. Even with matching line endings, an independent build produced different WebAssembly.

Use a separate test profile. Existing XP in a save is unaffected by this change. No compiled AutoPickup package is distributed here.

AutoPickup by Lukarbonite. Horizon Infinity changed drop attribution, block XP handling, the build pin and version metadata on 28 December 2026. The [AGPL-3.0-only license](LICENSE) applies to both patches.
