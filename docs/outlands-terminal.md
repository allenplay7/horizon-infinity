# ME crafting in full Outlands

**A blank CPU screen can mean AE2 has stopped.** Close the screen, stop moving items and exit cleanly. On a server, have everyone exit and stop the host. Back up the world and the profiles before changing any files. After restarting, check the CPU, storage and player inventory before requesting the same craft again.

On Horizon `0342a42`, opening a busy 4k CPU at normal speed stopped registry AE2 in a solo test. [Check the session log](outlands-smoke.md) for `trap/ae2-epoch-budget`. A single `ae2-wasm-busy` notice means a call was refused while another call was running. Reopen the menu and confirm the counts if the display lags.

## Check a saved crafting job

Stop the host first. Use the [read-only checker](../tools/check-ae2-job.py) from the pack source folder. Supply the world folder and the three block coordinates of the CPU. This example uses our Overworld test location. Add `--dimension minecraft:the_nether` for a Nether CPU.

```powershell
python -B tools/check-ae2-job.py .\Server\InfinityOutlandsPlus 162 29 174
```

| Exit code | What the save shows |
| --- | --- |
| 0 | No saved job on this Crafting Storage block or item. Check the rest of a multiblock before ordering again. |
| 1 | A job is present. It can be active, paused or waiting to return items. |
| 2 | The checker could not verify the block, item or job. Check the coordinates, dimension, slot and save version. |

If your inventory was full, look on the ground. In a stopped world, add `--loose-item` and give the coordinates of a block in the chunk where the drop landed. This example checks the Workshop test site.

```powershell
python -B tools/check-ae2-job.py .\Server\InfinityHarvest 406 220 298 --loose-item
```

The checker scans the entire 16 by 16 chunk at any height and prints the dropped item's block coordinates. It needs one candidate in that chunk. It recognizes Crafting Storage and saved jobs carried by a Crafting Unit, Crafting Monitor or Crafting Accelerator. Ordinary untagged non-storage parts are ignored. No matching item, multiple matches, a stack of two or more, or unreadable data give exit code 2. Check neighboring chunks if the item bounced across a boundary.

**Saved player pickup target present** means the saved item names a player for ordinary pickup. The checker keeps that identifier private. A pickup target does not stop hoppers or despawn. A drop can despawn or be collected when the world runs. Make room before returning to the site.

If you mined the CPU and stored the block, check the **container coordinates** and add `--container-slot N`. The top left slot is 0. Count from left to right, starting again on the next row with slot 9 in a barrel or single chest. For a double chest, use the coordinates and local slots of the half holding the item. This example reads the first slot of the Workshop handoff barrel.

```powershell
python -B tools/check-ae2-job.py .\Server\InfinityHarvest 408 220 301 --container-slot 0
```

Use a barrel, chest or hopper with one Crafting Storage or another CPU part carrying a saved job in the selected slot. If the checker reports **return waiting**, keep the item. [Replace it on the powered network](workshop-terminal.md) with room for the ingredients. Check for returned stock before starting another order. Empty slots, stacks of multiple CPUs and unknown data give exit code 2.

If a hopper minecart collected the item, give the cart's saved block coordinates and the slot from 0 to 4, counting from the left. This example reads slot 0 of the cart at the Workshop test site.

```powershell
python -B tools/check-ae2-job.py .\Server\InfinityHarvest 411 225 296 --hopper-cart-slot 0
```

Use the block containing the cart when the world was saved. Multiple hopper minecarts in that block give exit code 2. The cart check reports the slot and the job on its item. Pickup targets are reported by `--loose-item` only.

For a multiblock, start with the member with the lowest X, breaking ties by Y and then Z. Check the original location too if the shape changed. The result covers one saved block. It cannot tell you if a running network has power, room in a cell or an available assembler.

The interrupted order recorded 64 planks remaining. The CPU already held 20 planks along with 11 logs. That left **44 to produce**. One of the 11 queued crafts was in flight. Counting it twice would overstate the work left.

## Preview 13.1 trial

**Keep the current pack builds.** Upstream merged the [CPU menu fix](https://github.com/gtlux34/ae2-horizon/pull/10) and [terminal work split](https://github.com/gtlux34/ae2-horizon/pull/11). We built [Preview 13.1 from source](https://github.com/gtlux34/ae2-horizon/commit/64904cfe5fe8ad4d64992fc40339a640a4f4543a) and tested a disposable solo copy. The update checker correctly rejects a direct replacement on both sides of Outlands and Workshop. Expedition and Core require Preview 12.1. We changed those two requirements for the trial only and kept the [Core mining repair](outlands-drops.md#recover-ae2-machines-with-a-pickaxe).

| Test | Saved result |
| --- | --- |
| Open a busy CPU on the interrupted 64-plank order | The drive rose from 107 to 171 items. The player's two planks and all other carried items were unchanged. |
| Supply 32 logs and pause a new 128-plank order | The save held 30 logs and eight planks. It reopened paused. |
| Resume and run a 660-tick sprint | All 192 planks from the two orders were in storage. The original nine item types were unchanged. |
| Change the block Pattern Provider settings | Blocking on, Hidden and Until next pulse survived restart with the original pattern. |
| Mine the four repaired blocks and a Mysterious Cube | Each repaired block returned once. The Charger also returned its crystal. The Mysterious Cube dropped all four presses. |

Across four launches, JEI indexed 5,588 recipes each time. Five AE2 calls reported busy. The four saves preserved the player's item counts after removing test supplies. The pickaxe used five durability. [Trial measurements](../tests/ae2-preview13.json)

All 45 monitored progression files matched, but the provider menus and spatial pylon changed. This test covers saved settings only. We still need to check processing locks, cable providers, spatial migration and two guests. Preview 13.1 also lacks the pack trial's job-specific controls and repair for a paused return. Older readers cannot interpret new custom storage keys. Keep a complete pre-upgrade world and profile backup for rollback.

## Choose a build

Full Outlands offers the [Workshop AE2 fixes](workshop-terminal.md) as an option. Use **the same AE2 build on the host and every client**. Pause and Resume use different button IDs between builds. The filename stays the same, so check the version with the tool below. This change keeps the existing viewer and world packs. Workshop has its [own repair command](workshop-terminal.md#update-workshop). Registry RC2 does not include this setup.

For a **new** full Outlands install, add `--ae2-terminal` to the [normal commands](setup.md). Only run the second command when preparing a dedicated server.

```powershell
python tools/install.py --outlands --ae2-terminal
python tools/stage-server.py .\Server --outlands --ae2-terminal
```

For **existing full Outlands profiles**, test with copies first. Stop all processes using them. Use the folder containing `horizon-mods` for each path. Replace the examples with your paths. For solo play, omit the server steps. Repeat `--client` for other local guests, or update each computer separately before anyone joins.

```powershell
python tools/outlands-ae2.py --client "C:\Games\Outlands" --server .\Server --apply
python tools/check-outlands.py "C:\Games\Outlands" --ae2-terminal --files-only
python tools/check-outlands.py .\Server --server --ae2-terminal --files-only
```

Both sides should report **AE2 +infinity.4 verified**. [Compare all shared packages](outlands-multiplayer.md#check-the-host-and-clients-before-joining) to catch mismatched AE2 or JEI builds. The repair keeps the verified original as `.infinity-ae2-stock.hmod` in each upgraded profile. Horizon may warn that the saved version changed. Check the list and choose **Back Up and Open** only if the changes are expected.

To undo an existing-profile upgrade, stop everyone again and repeat the repair command with `--restore` in place of `--apply`. Restore your pre-upgrade world backup separately. The tool restores AE2 only. Fresh installs made with the switch have no previous archive to restore.

## Try job-specific controls

**Use these commands only for full Outlands.** Workshop has a [separate repair command](workshop-terminal.md#try-job-specific-controls). This optional trial makes Pause, Resume and Cancel apply to the job shown in the CPU window. It also refreshes crafting recipes after a server data reload. All clients and the host need the same build. Keep the existing Workshop and registry setups separate.

Back up your world and profiles, then stop every process using them. Use copies for the trial. Start from registry AE2 in full Outlands, the +infinity.4 patch above or a +infinity.6 trial with its original backup. Use the following commands from the source folder with your own paths. For solo play, omit `--server .\Server` and the pair check.

```powershell
python tools/outlands-ae2.py --controls --client "C:\Games\Outlands" --server .\Server
python tools/check-outlands.py "C:\Games\Outlands" --ae2-controls --files-only
python tools/check-outlands-pair.py --server .\Server --client "C:\Games\Outlands" --defaults
```

Look for **AE2 +infinity.7 verified** and a matching pair. Repeat `--client` for more local profiles. On separate machines, update and check each one. Add `--server` to the single-profile check for a server. The older `--ae2-terminal` check also accepts the older patches.

To leave the trial, stop everyone and run the first command with `--undo-controls` in place of `--controls`. It restores each profile’s own previous archive from `.infinity-ae2-before-controls.hmod`. The earlier stock backup stays separate. Check the versions again before playing, since the original profiles may have used different builds. Restore the world from your own backup if needed.

### Recovering a paused return

In an older build, pressing Pause after a cancellation could hold items indefinitely, even if a writable cell was later installed. The trial now recognizes an order that was already cancelled and lets storage take its remaining items. Make sure there is room for all the item types. Keep the original backups when updating from `+infinity.6`. Undo restores the archive from before the trial. The [.7 Windows test](outlands-smoke.md) indexed 5,588 recipes on each launch and verified a rollback to .4.

In a [Workshop reproduction](workshop-terminal.md#when-cancelled-items-stay-in-the-cpu), the same saved network returned 15 logs and four planks after one Resume click on `+infinity.4` or automatically with `+infinity.7`.

### What the trial checked

The following tests used `+infinity.6`.

- **Solo recovery.** A copy of the interrupted order started with 11 logs and 20 planks. We saved it paused with six logs and 40 planks. Resume after reload finished with 64 stored planks and the original two in the player’s inventory.
- **Two players on one CPU.** Both guests pressed Resume, then Pause. The restarted host kept 12 planks and 13 logs in the paused 64-plank order. Both players pressed Cancel. Those 25 items returned once. One player left the CPU open while the other requested 52 planks. Fresh Pause and Resume clicks controlled that replacement order. The CPU finished idle with 52 planks in storage.
- **Recipe changes with the terminal open.** All 12 crafting table transfers worked on the first attempt across nine guest reconnects. A temporary test recipe changed the four-plank square to a five-plank X. After we removed it, the square returned. Clearing the grid restored 96 stored planks every time. Enabling and disabling the test pack put the host 6.1 and 5.3 seconds behind.
- **Limits.** We tested delayed clicks against a replacement job in Rust. In game the guests sent fresh clicks. The multiplayer run used Windows loopback, one 4k CPU and supplied materials. Keep one person in charge of each order. Wait for Ready and verify the returned stock before ordering again.

[Solo check](../tests/test_outlands_solo_controls.py) · [Multiplayer measurements](../tests/outlands-controls.json) · [Source and build notes](../integrations/terminal/README.md#full-outlands-controls-trial)

### Moving a CPU during a job

**Wait for Ready before dismantling a CPU.** If you already mined the block that held an order, keep that exact item. In our solo Survival test the dropped 4k Crafting Storage carried the inputs and finished items. Replacing it on a powered network with free storage returned the items once. Check the terminal before ordering again. We used an iron pickaxe and normal block drops. Explosions, missing drops, other tools and third-party processing machines remain untested.

| Action in the .6 trial | Result |
| --- | --- |
| Pause a 256-plank order through a Crafting Unit above the 4k storage, then remove the upper block | The single 4k stayed paused with 61 logs and 12 planks. |
| Replace the upper unit and add one beside it to make an L | The CPU went offline. Its saved job stayed intact. After reopening, removing the extra unit restored the paused display. |
| Mine the lower 4k, save while carrying it and replace it after reload | The job was cancelled. The drive recovered 61 logs and 12 planks. The player kept 65 separate planks and used one as a step. |
| Withdraw those 12 and order 244 from the returned logs. Leave the area while paused | Both client and server reported the chunk unloaded. Returning showed the same job with 58 logs and 12 planks. Resume produced 244 stored planks. |
| Mine the 4k while a new 128-plank order runs | One log finished during mining. The dropped block carried 28 logs and 16 planks. Placing it returned those exact amounts. |

We supplied two Crafting Units, 96 logs and a pickaxe. We used teleports and protective effects and briefly targeted 60 ticks per second during the resumed order. We restored 20 before the running break. Six world openings indexed all 5,588 recipes. The session logged 13 AE2 busy notices, two Chunk Map busy notices and four dropped leave notifications. No group stopped. [Saved counts](../tests/outlands-break.json)

## Request a stack of planks

1. Connect an ME Drive with an item cell, an ME Crafting Terminal, a Pattern Encoding Terminal, a Pattern Provider and a 4k Crafting Storage block to the powered network. Put the Molecular Assembler beside the provider.
2. Insert a blank pattern in the encoder. Set one oak log as the input and check that the recipe produces four oak planks. Encode and move the pattern to the provider.
3. Store 16 oak logs. With no oak planks stored, click the craftable planks, request 64 and select the 4k CPU. The tested plan needed 112 bytes.
4. Start the order. On the registry build, leave the CPU screen closed while the order runs. Wait for 64 planks in the terminal before taking any out.

**If JEI leaves the grid empty**, check the output and ingredients before trying the transfer again. With the terminal open while a second guest joined, the first attempt left the grid empty. The retry moved four planks, and clearing the grid returned all four. The same transfer worked after a server reload. That reload put the host 10.5 seconds behind. Both clients finished loading all 5,588 JEI recipes again. [Test details](../tests/outlands-filters.json)

## Recovery test

A [saved 64-plank order](../tests/outlands-cpu.json) stopped with 11 logs and 20 planks in the CPU after AE2 exceeded Horizon’s 100 ms limit. Both copies started from that same interrupted job. The player had two separate planks throughout.

| Copy | Observed result |
| --- | --- |
| AE2 +infinity.4 with the original test’s JEI +infinity.3 | The job finished. The saved drive held all 64 planks and the CPU had no remaining order. |
| AE2 +infinity.4 with JEI +infinity.5 | The busy menu showed 36, then 52 of 64, then Ready. JEI transferred a crafting table recipe. Taking one table refilled the grid. Returning the grid to storage left 60 planks in the saved drive. |

The second copy logged one refused AE2 call. Neither copy logged a stopped group. This test covers the specific order above. See the shared tests below for full cells. Larger networks still need testing.

## Shared crafting and blocked returns

Two allowlisted Survival guests on one Windows machine shared a full Outlands server. Both clients and the server used AE2 `+infinity.4` and JEI `+infinity.5`. The players used supplied logs and coal, teleports and a copy of the solo network.

- One player requested 256 planks. The other paused at 24. Both saw 24 of 256 before and after a server restart. The first player resumed the job, then the server ran at 60 ticks per second until completion and returned to 20. Both terminals and the stopped save showed 256 planks. The original 60 planks stayed with the first player.
- For a second order, one player paused at four of 128 planks. The other took both cells out of the drive. **Cancel left the CPU busy** with 31 logs and four planks. The stopped save showed zero remaining work. After restart, putting the 1k cell back released the CPU automatically. All 31 logs and four planks returned to storage. The player’s 316 earlier planks stayed separate.

If a cancelled order still shows items in the CPU, keep the network powered and make sure a writable cell has room for every item type. Wait for the items to return before placing a new order. The [saved counts](../tests/outlands-cpu.json) cover an empty drive and a cell at its item type limit. We also tested [byte capacity](#when-the-cell-runs-out-of-bytes) and [filters](#when-a-filter-blocks-the-return) separately.

### When only one item type fits

The two players took out the earlier four planks and requested 124 from the returned 31 logs. They paused after the first craft, removed the 16k cell and added 55 different items to the eight types left on the 1k cell. The 1k cell had free bytes but no room for new item types.

| After cancelling | Still held in CPU | Returned to 1k cell | Cell total |
| --- | --- | --- | --- |
| All 63 types occupied | 30 logs and 4 planks | None | 161 |
| Restart, remove the only black concrete | 30 logs | 4 planks | 164 |
| Restart, remove the only black terracotta | Nothing | 30 logs and 4 planks | 193 |

The CPU stayed busy until both types fit. The earlier 320 planks stayed in one guest’s inventory. The other guest kept the 16k cell and both withdrawn blocks. All other stored items matched across the three saves.

### When the cell runs out of bytes

The same server continued with one guest. A new 120-plank request consumed the 30 returned logs. After the first craft, the guest paused the CPU, deposited 4,128 supplied cobblestone, then cancelled. The only 1k cell had two free type slots, but all 1,024 bytes were allocated.

A new type costs eight bytes in this cell. Each byte of item space holds eight items. The guest restarted the server before each withdrawal.

| Cobblestone withdrawn in total | Planks returned | Logs returned | Still in the CPU |
| --- | --- | --- | --- |
| 0 | 0 | 0 | 4 planks and 29 logs |
| 64 | 1 | 0 | 3 planks and 29 logs |
| 128 | 4 | 0 | 29 logs |
| 192 | 4 | 29 | Empty |

All four stopped saves balanced. The guest kept the original 324 planks. The final cell held 4,128 items across 63 types and the job cleared. When making space, allow for each new type as well as the items themselves.

### When a filter blocks the return

**Check what the cells accept, even if the CPU says 8/8.** A cell may have free space and still reject finished items. Add a cell that accepts the items shown on the CPU or change the filter in a Cell Workbench. Wait for the CPU to clear before you request more.

Two guests tried both cases on the [same network](../tests/outlands-filters.json).

| What stayed in the CPU | What released it after restart |
| --- | --- |
| 29 oak logs from a cancelled order for 116 planks | The only cell accepted black concrete. Adding oak logs to its filter let all 29 return. The guest kept the sample log used to set the filter. |
| Eight finished planks made from two of those logs | The cell accepted logs but excluded planks. Restoring an unfiltered 1k cell released the eight planks without another order. |

The saved network held 27 logs and eight planks. The other 61 stored item types matched their starting counts. One guest had already withdrawn the four original planks. A rejected cobblestone deposit left all 192 blocks with that guest.
