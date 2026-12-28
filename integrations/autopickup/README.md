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

## Long veins and crop harvesting

The [third patch](mining-history.patch) is a source-only experiment. The [Workshop mining switch](../../docs/workshop-mining.md) still checks for `1.4.21+infinity.2`.

A Rust test recorded a miner's first break, more breaks in the same tick and finally another miner's break beside the first. It then asked who owned an unannounced item and XP inside the first block. At 256 records the second build answered correctly. At 257, 258 and 1,024 it chose the neighbor and lost the protection against merging XP with a nearby orb. In a separate test, an earlier click on the same block took priority over its later break for items.

The third build remembers up to 4,096 distinct broken positions per tick across dimensions. It still keeps 256 recent records for falling columns. A break clears older clicks at that position. A subsequent harvest can claim items while the XP stays with the miner. Explicit drop announcements still take precedence, including drops with no owner. When the limit is exceeded, AutoPickup stops guessing by proximity for unrecorded positions until the next tick.

All seven simulated sizes from 64 through 1,024 retained the first miner and merge protection. The server's normal vein limit is 64 blocks. These simulations exercise event ordering and record counts. Server load remains untested at this scale. Horizon still omits the incoming XP source during an orb merge. Furnace or bottle XP close to a fresh break needs separate testing.

### Two guests sharing one wheat plant

The host supplied mature wheat on farmland. Both Survival players used empty hands with Right-Click Crops 2.0.1 and automatic pickup enabled. Each test started with a fresh plant. A right-click harvested and replanted it. A targeted break removed it.

| Input | West received | East received | Crop left |
| --- | --- | --- | --- |
| West harvested, then East broke | 1 wheat, 2 seeds | 1 seed | None |
| East broke, then West clicked | Nothing | 1 wheat, 1 seed | None |
| Both harvested together | 1 wheat, 2 seeds | Nothing | Age 0 |
| West harvested while East broke | 1 wheat, 2 seeds | 1 seed | None |
| East harvested while West broke | 1 seed | 1 wheat, 3 seeds | None |

The three paired requests overlapped by 12–33 ms on the control machine. Their exact order within server ticks is unknown. Both guests saw the same final crop state. No loose items remained. A preliminary untargeted swing missed the smaller replanted crop. For the five measured tests the guests stood at right angles and aimed breaks at the crop coordinates.

The same players then mined adjacent six-block veins with supplied Silk Touch picks. West received all six diamond ores and East all six emerald ores, three of each in deepslate. Each pick lost six durability. XP stayed at 1,215 and 388. After removing the test supplies and drops, both players had their starting inventories, health and positions. The stopped save retained 93 chests in the drive and all 12 test cells were empty.

[Recorded results](../../tests/workshop-mining-history.json) · [Replay checks](../../tests/test_workshop_mining_history.py)

## Build from source

Use a clean checkout of [Lukarbonite/AutoPickup at 9d61cc9](https://github.com/Lukarbonite/AutoPickup/tree/9d61cc9145d2ec675a8d52500f702b72b4e0aec1/horizon) with LF endings. The release tag for the Java mod lacks the Horizon folder. From the repository root with Horizon SDK 0342a42 and the Rust 1.99.1 toolchain available, run

```powershell
git -c core.autocrlf=false apply --directory=horizon PATH_TO/block-xp.patch
# For the two-miner trial, also apply this patch before building.
git -c core.autocrlf=false apply --directory=horizon PATH_TO/mining-pair.patch
# For the separate harvesting experiment only, apply the third patch as well.
# git -c core.autocrlf=false apply --directory=horizon PATH_TO/mining-history.patch
Set-Location horizon
cargo test --locked --lib --offline
cargo horizon-mod build --wasm
cargo horizon-mod check target/horizon-mod/autopickup.hmod
```

The [paired trial](../../docs/workshop-mining.md#reproduce-the-source-inputs) has a separate tool to recreate its exact source inputs. Eleven unchanged text files used CRLF. An all-LF checkout changes the archive hash. Even with matching line endings, an independent build produced different WebAssembly.

Use a separate test profile. Existing XP in a save is unaffected by this change. No compiled AutoPickup package is distributed here.

AutoPickup by Lukarbonite. Horizon Infinity changed drop attribution, block XP handling, the build pin and version metadata on 28 December 2026. The [AGPL-3.0-only license](LICENSE) applies to all three patches.
