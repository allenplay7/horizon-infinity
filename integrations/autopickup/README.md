# Block XP in AutoPickup

The [Workshop ore tests](../veinminer/README.md#diamond-ore-and-experience) cover this server-side trial with the paired Vein Miner change. Standard installations still use AutoPickup 1.4.21.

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

The [Workshop mining switch](../../docs/workshop-mining.md) includes this [third patch](mining-history.patch) and the furnace fix in `1.4.21+infinity.4`.

A Rust test recorded a miner's first break, more breaks in the same tick and finally another miner's break beside the first. It then asked who owned an unannounced item and XP inside the first block. At 256 records the second build answered correctly. At 257, 258 and 1,024 it chose the neighbor and lost the protection against merging XP with a nearby orb. In a separate test, an earlier click on the same block took priority over its later break for items.

The third build remembers up to 4,096 distinct broken positions per tick across dimensions. It still keeps 256 recent records for falling columns. A break clears older clicks at that position. A subsequent harvest can claim items while the XP stays with the miner. Explicit drop announcements still take precedence, including drops with no owner. When the limit is exceeded, AutoPickup stops guessing by proximity for unrecorded positions until the next tick.

All seven simulated sizes from 64 through 1,024 retained the first miner and merge protection. The server's normal vein limit is 64 blocks. These simulations exercise event ordering and record counts. Server load remains untested at this scale. Horizon still omits the incoming XP source during an orb merge. The [furnace experiment](#multiplayer-furnace-xp) checks one source of nearby XP.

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

## Multiplayer furnace XP

**On older builds, wait for nearby miners to finish before taking furnace output.** AutoPickup .3 can send the XP to the miner. The optional Workshop trial now requires `.4` for new installs.

A Survival player took four gold ingots and got four XP in a control run. When the other player broke a snow layer at the same time, the furnace user kept the ingots but the miner could get all four XP. Snow awards no XP. The miner also got the XP after removing a torch in Creative. In Survival the instant torch break ran later and the furnace user got the XP.

The test used a private dedicated Workshop server. We smelted four raw gold with coal, then restored the same four ingots and recipe count for repeatable trials. For the torch and snow comparisons both players stood in the same places. The miner aimed at `408, 220, 298`. The furnace user stood 0.1 blocks beyond its east edge. The actual furnace was at `409, 220, 299`.

We sampled game time while the target block and gold were present and again when both were gone. A difference of one tick puts both actions in the same server tick. We slowed the server briefly to help line them up. The [full results](../../tests/workshop-furnace-xp.json) include slower attempts too. Each XP pair lists the miner first and the furnace user second.

The [fourth patch](furnace-xp.patch) listens for a guest taking furnace output. Horizon emits the XP at that guest’s feet. AutoPickup leaves matching orbs alone until a new break, the next extraction or the end of the tick. It still handles items at those coordinates. This gives the guest a chance to pick up the XP normally. Another player can still collect a loose orb.

The integrated single-player owner does not use this guest event. The merge hook still omits the incoming orb’s source and position. Another award at exactly the same spot can also pass through. A bottle breaking in the same tick as mining still needs a separate test.

[Timing checks](../../tests/test_workshop_furnace_xp.py) · [Build and setting checks](../../tests/test_workshop_furnace_build.py)

### Results with and without Clumps

| AutoPickup | Clumps | Furnace payouts that reached the furnace user | Same-tick Survival snow trials that paid the furnace user |
| --- | --- | ---: | ---: |
| .3 | On | 5 of 9 | 0 of 2 |
| .3 | Off | 3 of 6 | 0 of 2 |
| .4 | Off | 6 of 6 | 2 of 2 |
| .4 | On | 5 of 5 | 2 of 2 |

The full set of 26 payouts includes the control, Survival and Creative runs, and attempts that spanned several ticks. The tests deliberately varied timing and game mode. The counts describe these trials and do not estimate how often a player will encounter the bug. The first .4 comparison changed only the server archive while both clients stayed on their title screens. AutoPickup runs on the server. The last batch loaded .4 in all three profiles and enabled Vein Miner’s debug messages.

### Mining XP during a furnace payout

Two Survival tests on .4 with Clumps enabled paid both sources in one tick. West mined three diamond ores and received 18 XP on the first run and 16 on the second, matching Vein Miner’s messages. East took four gold ingots and got four XP each time. West’s pick lost three durability per three-block vein.

In a separate test, West received six diamonds and 29 XP. East received six emeralds and 35 XP. The first attempt to place a nearby 62-XP orb ended before mining when East picked it up. We moved East one block farther away. During the repeat, West mined with Silk Touch and East earned 33 XP. The existing orb kept its identity and 62 XP until West collected it after simulation resumed. Both players retained the XP from testing on the private host. The temporary ores, tools, ingots, furnace and torch were cleared.

[Ore and XP results](../../tests/workshop-furnace-ore.json) · [Award checks](../../tests/test_workshop_furnace_ore.py)

### Slabs, bottles and crafting jobs

With Clumps enabled, East stood on a bottom slab and collected four gold ingots four times while West broke snow. East got all 16 XP. Console probes placed two of the four pairs of actions within a single tick. The other two spanned two ticks.

East threw a Bottle o’ Enchanting at the ore and collected its eight XP before mining began. For the repeat, East moved two blocks sideways. The second bottle left one nine-XP orb. With simulation paused, West mined six diamonds for 24 XP and East mined six emeralds for 28 XP. The server showed the same orb with the same nine XP before and after both breaks. East collected it after simulation resumed. This checks an existing orb. The bottle had already broken when the miners started.

Both guests then had their original inventories and positions restored for the final save. Earlier in this session, two simultaneous harvest requests produced one wheat and left a replanted crop. An enabled hopper below a loaded Crafting Unit prevented the break. After removing the hopper, the miner recovered the unit and its contents. Mining two adjacent copies returned both distinct material lists. With block drops disabled, two six-block veins cost six durability each and gave neither guest items or XP.

[XP replay](../../tests/test_workshop_mining_xp.py) · [Harvest, hopper and job replay](../../tests/test_workshop_mining_compat.py)

### Single-player furnace output

In a separate Workshop test world, we switched only AutoPickup from 1.4.21 to .4 and accepted Horizon’s **Back Up and Open** prompt. The owner kept all five Infinity items from the Creative art check. We switched to Survival and supplied four raw gold and one coal in a furnace, then accelerated the smelt. Shift-clicking the output gave four ingots and raised XP from 83 to 87. The recipe counter cleared. Reopening the empty furnace left XP at 87.

After removing the temporary furnace and ingots and returning to Creative, we compared the saved player with Horizon’s backup. The inventory, location and mode matched, with four extra XP. This [replay](../../tests/test_workshop_furnace_owner.py) checks an owner alone. Horizon’s local menu bypasses the guest extraction event, so simultaneous mining by a guest on a locally hosted world still needs testing.

## Build from source

Use a clean checkout of [Lukarbonite/AutoPickup at 9d61cc9](https://github.com/Lukarbonite/AutoPickup/tree/9d61cc9145d2ec675a8d52500f702b72b4e0aec1/horizon) with LF endings. The release tag for the Java mod lacks the Horizon folder. From the repository root with Horizon SDK 0342a42 and the Rust 1.99.1 toolchain available, run

```powershell
git -c core.autocrlf=false apply --directory=horizon PATH_TO/block-xp.patch
git -c core.autocrlf=false apply --directory=horizon PATH_TO/mining-pair.patch
git -c core.autocrlf=false apply --directory=horizon PATH_TO/mining-history.patch
git -c core.autocrlf=false apply --directory=horizon PATH_TO/furnace-xp.patch
Set-Location horizon
cargo test --locked --lib --offline
cargo horizon-mod build --wasm
cargo horizon-mod check target/horizon-mod/autopickup.hmod
```

The [paired trial](../../docs/workshop-mining.md#reproduce-the-source-inputs) has a separate tool to recreate its exact source inputs. Eleven unchanged text files used CRLF. An all-LF checkout changes the archive hash. Even with matching line endings, an independent build produced different WebAssembly.

Use a separate test profile. Existing XP in a save is unaffected by this change. No compiled AutoPickup package is distributed here.

AutoPickup by Lukarbonite. Horizon Infinity changed drop attribution, block XP handling, the build pin and version metadata on 28 December 2026. The [AGPL-3.0-only license](LICENSE) applies to all four patches.
