# Workshop terminal integration

[Installation and gameplay](../../docs/workshop-terminal.md) · [Locked inputs and outputs](../../pack/workshop-terminal.json)

## AE2

The upstream [AE2 Horizon release](https://github.com/gtlux34/ae2-horizon/releases/tag/v0.8.7-preview.12.1) includes Rust source and notices. The installer verifies the [registry archive](https://github.com/horizon-rust/horizon-mods/releases/tag/ae2_horizon-0.8.7-preview.12.1) before using it. The local variant retains the upstream filename, with its own manifest version and SHA-256. It is used on both sides of the full Workshop installation.

Four calls exceeded the default WASM hook budget in different test runs.

- On opening a crafting terminal, the client resolved registry IDs and display names for up to 3,000 items in one tick. The [source patch](ae2.patch) keeps the original limit and processes up to 48 entries per client tick with a four-millisecond time check. The server handles queries during indexing. Once ready, the client refreshes localized sorting. Resource reloads discard this cache.
- Transferring a recipe decoded the full crafting list in one server call. The server now decodes only the requested entry during a transfer. Lookups return no recipe until that entry has been indexed.
- The first fix, `+infinity.1`, fetched the crafting list during level startup. On one solo reopen the host call ran past the limit while receiving its response. Version `+infinity.2` waits for a crafting or pattern terminal to open. It uses a separate end-of-server-tick hook, waits up to 12 busy ticks for time to spare, then fetches the list. Subsequent end ticks decode at most 128 records, checking for spare time every 32. Data pack sync invalidates the index. Server shutdown clears it. The SDK still returns the list in one call, which can exceed the limit under load.
- Opening a busy crafting CPU in `+infinity.2` exceeded the 100 ms hook deadline in `screen_draw` while looking up registry IDs. In `+infinity.3` the CPU and Level Emitter request missing icons from one cache. A client tick gets the key list on first demand, then looks up at most 48 keys per tick with a four-millisecond time check. Lookups pause when all requested icons are known. Connecting, leaving or reloading resources clears the cache.

These changes use the original Horizon hook limits. The server still validates the recipe, inventory and network before moving ingredients. This patch does not change the crafting recipes.

### Crafting CPU windows

Horizon `0342a42` [reloads block entities on a data write](https://github.com/horizon-rust/horizon/blob/0342a42/crates/horizon-client/src/game/modding/native_block_entity_loot.rs#L63-L84). The [decoder starts with empty menu slots](https://github.com/horizon-rust/horizon/blob/0342a42/crates/horizon-client/src/save.rs#L1177-L1184). The [server pads the missing slots with zeroes](https://github.com/horizon-rust/horizon/blob/0342a42/crates/horizon-client/src/lan/containers.rs#L1601-L1614) when sending an update. That can briefly make a working CPU look like a zero-capacity machine and disable its buttons.

AE2 `+infinity.4` reads the existing menu slots immediately before writing each CPU job and restores them after a successful write. This uses the same block entity handle. The next CPU tick refreshes progress. Saved job data remains authoritative. The two buttons send separate pause and resume requests, so repeated requests for the same state leave it unchanged. The patch uses the existing 136 slots and the existing job format.

### Sample two CPU windows

Use two Windows clients with English text, default font, GUI scale 2 and a 960 × 600 window. Open the same active CPU on both. Run the [screen sampler](../../tests/measure-workshop-cpu.ps1) in PowerShell 7.2 or newer from the project root. Set the three paths to the client control executable and each local control socket.

```powershell
./tests/measure-workshop-cpu.ps1 -Controller $controller -FirstSocket $west -SecondSocket $east -Samples 36
```

The script captures one window at a time, compares the heading to the three known text masks and deletes each temporary image. An unknown reading needs visual review. The [recorded sample](../../tests/workshop-cpu-display.json) uses R for running, O for offline and P for paused. Times are elapsed milliseconds at the end of each pair. The [test](../../tests/test_workshop_cpu_display.py) checks those observations and the material counts. With `INFINITY_TERMINAL_PAIR_WORLD` set to the stopped test world, it also checks the CPU, cell, assembler and terminals.

### Reproduce the code changes

Start from a clean folder containing the extracted files of the pinned upstream archive. Omit the old `mod.wasm` and generated `uses.json`. Use the Horizon mod tools for `0342a42` and Rust 1.99.1.

```powershell
git -c core.autocrlf=false apply --whitespace=nowarn PATH_TO/ae2.patch
cargo horizon-mod build --wasm
```

The new archive contains the corresponding source and notices. [repack.py](repack.py) takes the original and built archives as bytes and reuses unmodified compressed members. The [ZIP delta tool](../wasm/delta.py) verifies that every upstream asset is borrowed from the original archive. The installer reconstructs the tested output from `ae2.delta` and the verified input. Run `python tools/verify-workshop.py` from the pack root to verify the reconstructed archive and the native sources.

The AE2 code and this change are licensed under [LGPL 3.0 or later](LICENSE), with the [GPL terms](COPYING.GPL-3.0). The original archive retains its separate asset license and attribution.

## Full Outlands controls trial

[Trial and rollback](../../docs/outlands-terminal.md#try-job-specific-controls) · [Exact builds](../../pack/outlands-controls.json) · [Multiplayer results](../../tests/outlands-controls.json)

In `+infinity.7`, loading a cancelled order (zero remaining) ignores a saved pause flag so the CPU can flush its stock. The external job API also rejects changes to cancelled orders. The Rust regression `paused_returns_from_older_menus_recover_without_resuming_live_orders` checks both states. [Workshop recovery](../../docs/workshop-terminal.md#when-cancelled-items-stay-in-the-cpu) used a stopped save from `+infinity.4`. For earlier measurements see the [previous pin](../../pack/outlands-controls-v6.json) and its [source patch](ae2-controls-v6.patch).

Since `+infinity.6` a click must match the last drawn menu, job token and pause state. The server checks the owner’s level, position, block entity handle including generation, job sequence and token when applying the action, even for deferred clicks. A nonzero 28-bit counter stops at its limit and never wraps. Two 14-bit parts ride above the low 16 capacity bits of the first two data slots. Action buttons use positive 32-bit IDs. Page buttons, all 136 slots and saved jobs retain their existing formats. The Rust test `stale_job_buttons_cannot_control_a_replacement` covers a delayed button. We have not injected a delayed packet in play.

A guest joining used to invalidate the server recipe index. Now `tags_updated` invalidates it on `TagsUpdateCause::ServerDataLoad`. An open crafting or pattern terminal requests a rebuild of a previously built, dirty index on refresh. The deferred fetch and bounded decoding still apply. The initial unpaged SDK read can still exceed the 100 ms budget. If a transfer does nothing, check the grid and logs, reopen the terminal and retry after indexing.

To rebuild, extract the verified `+infinity.4` output from the Workshop instructions above. Omit its old `mod.wasm` and `uses.json`. From that extracted folder use the same SDK and Rust toolchain.

```powershell
git -c core.autocrlf=false apply --whitespace=nowarn PATH_TO/ae2-controls.patch
cargo test --lib --offline
cargo horizon-mod build --wasm
```

The [incremental patch](ae2-controls.patch) starts from the `patch_base` digest. The [binary delta](ae2-controls.delta) instead starts from the **original registry archive**, including when upgrading a repaired profile. It reuses 3,861 compressed members including all 2,201 assets. The same license and notices apply. The intermediate `+infinity.5` build in the test record was a private experiment.

## Loaded CPU trial

The [AE2 fork](https://github.com/allenplay7/ae2-horizon/commit/9727abcca12c401f6f2465da2d297fb48e4bc020) checks the block carrying a crafting job before the game removes it. The fork targets Preview 13.1. The [Workshop backport](ae2-controls-guard.patch) applies to Preview 12.1 `+infinity.7`. Only the backport ran on the dedicated server. Both changes use the AE2 license above. The [mining trial](../../docs/workshop-mining.md) requires the later collector patch and two companion builds.

To reproduce the trial, start from a separate extraction of the [verified controls archive](../../pack/outlands-controls.json). Exclude its generated `uses.json` and `mod.wasm`. Apply the patch from that folder with the same SDK and Rust toolchain used above.

```powershell
git -c core.autocrlf=false apply PATH_TO/ae2-controls-guard.patch
cargo test --locked --lib --offline
cargo horizon-mod build --wasm
cargo horizon-mod check target/horizon-mod/ae2_horizon.hmod
```

The [trial digest](../../tests/workshop-cpu-guard.json) covers the result of running [reuse_members](repack.py) on the stock registry archive and the build. Only the manifests, lockfile, two Rust sources, usage report and WASM changed from `+infinity.7`. Keep all test clients and the dedicated host on the same archive in an isolated profile. Do not replace files inside a managed install.

The server checks the main inventory and hotbar. It tries an item in a seemingly empty slot inside a transaction that always rolls back. This avoids counting unreadable items as free space. The guard leaves idle CPU blocks alone.

| Dedicated server test | Result |
| --- | --- |
| Paused job, all 36 slots occupied | Job and tool durability unchanged. No drop. |
| One free slot, bare hand, Creative or block drops disabled, tested separately | Same job still in place after each attempt. |
| One free slot, Survival, stone pickaxe, automatic pickup on | One CPU collected. Reinstallation returned 15 logs and four planks once. |
| Idle storage, full inventory | One ordinary drop. The guest collected it and rebuilt the CPU. |
| Running order, full inventory | Mining refused. After an 800-tick sprint, the eight chests were in the drive. |

The [save checks](../../tests/test_workshop_cpu_guard.py) counted the original 69 chests and eight new ones after restoring the profile. The check runs before player mining. It does not reserve the resulting item, assign an owner, prevent explosions or restrict who can control shared orders. Automatic pickup was enabled. With two guests and automatic pickup disabled for the miner, the visitor picked up the loaded CPU and reinstalled it. All 16 logs returned to the drive.

### Reserving loose CPU drops

The [follow-up in the fork](https://github.com/allenplay7/ae2-horizon/commit/70e93c380f273aa7fe1013b36ae635869de4e9e5) waits until automatic pickup has run. If an item spawns, the server compares its dimension, exact position, item, count and components with the saved drop. A unique match gets the miner as its pickup target. Pending records expire after two tick ends. The mod keeps at most 64 and clears them on shutdown. It never writes a replacement stack to the player.

To build the Preview 12.1 trial, apply [the second patch](ae2-controls-owner.patch) immediately after the guard patch above, before testing and building. It takes `+infinity.8` to `+infinity.9` under the same license. See the [build hashes and test results](../../tests/workshop-cpu-pickup.json).

[Two-guest checks](../../tests/test_workshop_cpu_pickup.py) covered full inventories, pickup off, a visitor trying to collect while the miner was disconnected, a server restart and pickup on again. The miner recovered the same 16 logs each time. After an 800-tick sprint the drive held eight new chests. We returned the original 77 and verified all 85 after restoring the stock Workshop profile.

The pickup target does not prevent despawning, explosions or another player mining a shared CPU. We tested automation separately on the same server with no guests. We summoned copies of the earlier job stack and plain 1k storage with a synthetic pickup target and a 300-tick pickup delay. After 16 ticks both a stationary hopper and a hopper minecart had collected each type in separate rounds. The job components survived intact. Other drop handlers and unmatched spawns still need testing. Neither trial is installed by default.

### Loaded Crafting Unit and mining notices

The [plain-unit test](../../tests/workshop-cpu-plain.json) put the job on a Crafting Unit, then removed the other CPU blocks. A full inventory still stopped the break even when the CPU screen no longer showed an active job. The HUD captures did not show the explanation.

The [AE2 fork change](https://github.com/allenplay7/ae2-horizon/commit/122ace536b97ba30f2ccc93a7564cc30d60f2b4e) sends a private chat line to the player mining the block. Repeated warnings for the same reason are suppressed for 60 server ticks. A different player or a different reason gets its own timer. All timers clear on server shutdown.

To test the Preview 12.1 backport, apply [the notice patch](ae2-controls-notice.patch) after the owner patch, then follow the same build and repack steps. It takes `+infinity.9` to `+infinity.10`. The [two-player test](../../tests/workshop-cpu-notice.json) found a remaining pickup problem with Vein Miner 0.1.3. The [Vein Miner follow-up](../veinminer/README.md) tested a fix on the same save. Keep these builds in an isolated test profile.

### Checking for hoppers before mining

The [AE2 fork](https://github.com/allenplay7/ae2-horizon/commit/0328fc0cea1e41b22aeb97802bd4678b06f04fbb) can stop a player from mining a block that holds a crafting job. It checks for an enabled hopper directly below or a nearby enabled hopper minecart whose intake or body could reach the new item. It tells the miner which collector to disable. It checks even when automatic pickup is on or the collector is full.

For the Preview 12.1 test, apply [the collector patch](ae2-controls-collector.patch) after the notice patch, then build and repack as above. This takes `+infinity.10` to `+infinity.11`. Pair it with the [tested Vein Miner](../veinminer/README.md) and [AutoPickup](../autopickup/README.md). Stock Vein Miner can move a secondary drop to a different block after the check.

In the [two-player Workshop trial](../../tests/workshop-cpu-collector.json), the miner tried to break a detached Crafting Unit holding a copy of a paused order. An active hopper stopped the break. Vein Miner removed an idle neighbor and left the job in place. A minecart rolled one block away and back between attempts. The miner could recover the job with the hopper locked, the cart away or the cart disabled. All three recovered units held 13 logs and 12 planks each. The temporary items were cleared after inspection.

The check uses the collector positions at break time. A cart can roll in later, a hopper can unlock and a loose item can fall or drift. A collector outside the initial pickup area can still take a job. Keep collection paths clear until the CPU is back in your inventory. These builds remain experimental.

## Foundry JEI

The [Foundry repository](https://github.com/allenplay7/iron-furnaces-horizon/blob/ffb64b0eb97d6df365501d387eaa6bff9b5b77c4/tools/stage_jei_ae2_transfer.py) maintains the JEI companion change under MIT. The Workshop installer applies [three exact substitutions](jei.json) to the verified dev.17 companion or the previous .17.1 companion before compilation. The .17.2 viewer adds the standard, compact and tall wireless crafting menus. Storage-only menus stay excluded. The changes cover the crafting menu list, manifest version and notice. The full source must match the expected digest before and after patching. Recipe placement stays with AE2's existing server handler.
