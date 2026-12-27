# Outlands startup and reopen

[Install](setup.md) · [Choose a viewer](outlands-viewer.md) · [Per-mod gameplay checks](outlands-checks.md) · [Results](../tests/jei-batches.json)

## Current full Outlands viewer

[JEI .5 results](../tests/jei-logout.json) cover seven Windows launches on seed 1 and a dedicated test on loopback. The trial used 70 client archives, 55 server archives and ten world ZIPs. The viewer was the only mod changed. The server reopened the same disposable world tested with [.4](../tests/jei-settle.json).

| Event | Completed indexes | Host reads |
| --- | ---: | ---: |
| New solo world and six reopens | 7 | 7 |
| Dedicated join and five rejoins | 6 | 6 |
| Server reload while connected | 2 | 2 |

Each index contained 5,588 recipes. The 8,695,998-byte reply took 36–50 ms of host time. The guest requested a recipe while JEI decoded the list, then requested uses during a reload. Both opened when ready. The crafting grid accepted nine cobblestone and produced one compressed block. Unpacking after reload restored all nine. Both sides retained the stack across five rejoins. Closing another filled grid returned the inputs.

The smoke command now requires exactly one host read on each ordinary solo start without a reload. Late leave and busy callback warnings still occurred in this trial. Timings on one machine cannot establish safety under the 100 ms limit on other computers. [Viewer choices and recovery](outlands-viewer.md)

### Two simultaneous guests

[Two Windows clients on one loopback server](../tests/jei-pair.json) completed 25 indexes across 21 guest connections and two server reloads. Each index needed one host read of 5,588 recipes. Reads took 34–84 ms, with the slowest while the second client was starting. Neither client nor the server logged a stopped mod group. Both players transferred a recipe into the same crafting table independently. The two grids kept their inputs across a reload.

The server ran at 20 TPS before the first reload and at the final check. It fell 4.58 and 4.26 seconds behind during the reloads. Schedule reloads between play sessions. [Close crafting screens before disconnecting](outlands-multiplayer.md#before-disconnecting) to avoid dropping ingredients.

## Earlier installer with the tooltip fix

**[All four Windows launches passed](../tests/waila-replies.json).** Both setups loaded 117 chunks on first launch and reopen. Both reopened maps scanned six pages in batches of at most 1 ms. All four saves ended with no pending map regions.

| Recipe viewer | First launch | Reopen |
| --- | --- | --- |
| Default WASM | 5,588 recipes in 23 batches | 5,588 recipes in 24 batches |
| Optional native | Loaded and saved | Reopened and saved |

Both native runs logged a dropped leave notification after the map saved. The native check does not count recipes.

In a separate solo test on seed `4242`, the chest tooltip showed 19 gold ingots, then 33 amethyst shards after the inventory changed. Reopening restored the same 33 shards. Chunk Map recovered one pending region, checked 225 entries over 120 pages and finished the second save with zero regions pending. [Multiplayer checks](outlands-multiplayer.md#block-details-after-a-disconnect)

## Earlier installer with paged map loading

**All four Windows launches passed.** The default and native viewers each opened a new world and reopened it with 117 chunks. The reopened maps scanned six pages, with a longest page of 2 ms on the default run and 1 ms on the native run. Both reopens logged a late leave notification after the map saved with zero regions pending. The default viewer loaded all 5,588 recipes in 23 batches each time.

Fresh and reopened worlds now need a completed [Chunk Map scan](map-recovery.md#folder-scan-results) and a final save with zero regions pending. The check records entries, page count and the longest page. Missing results, unresolved scan errors and unsaved regions fail the run. [Map scan test record](../tests/map-scan.json)

## Earlier Infinity Core installer

**Default viewer** passed first launch and reopen with all 5,588 recipes, including the [Relay and Core](outlands-core.md). Both runs loaded 31 WASM modules and 117 chunks, joined Chunk Map and saved. Decoding took 26 and 25 batches respectively, with a longest batch of 4 ms. The reopen logged a dropped leave message after the map finished saving.

**Optional native viewer** also passed both launches with 30 WASM modules. Both loaded 117 chunks and saved the map. The reopen had the same late leave message. This test does not count recipes in the native viewer.

[Earlier measurements](../tests/outlands-core.json) include two guests sharing a powered Grid on the matching server. Both loaded all recipes on both joins. The [server exit fault](outlands-multiplayer.md#block-details-after-a-disconnect) and [separate map timeout](map-recovery.md#if-there-are-zero-pending-segments) still need attention on this Horizon build.

## Ten ZIPs before the Core update

The earlier [storage integration retest](../tests/miner-power.json) repeats these checks with [Miner power](outlands-power.md) available. The earlier viewer comparison used the registry storage package.

Both default solo runs logged a dropped leave notification after Chunk Map finished saving with zero regions pending. The world reopened successfully. The same warning appeared before the storage change. The smoke check reports it as `late-leave-on-shutdown` only after that save message. An earlier occurrence fails the check. The dedicated storage test showed no dropped leave.

**The default viewer passed both launches.** That version applied a [recipe loading fix](../integrations/jei/README.md) to JEI on the client and server. The original registry viewer stopped during a previous reopen even though the game reported success.

| Recipe viewer | First launch | Same world after restart |
| --- | --- | --- |
| **Default WASM 0.5.0+infinity.3** | 5,586 recipes ready | 5,586 recipes ready |
| Original WASM 0.5.0 (`--stock-jei`) | Passed | Exceeded the 100 ms hook limit |
| Optional native JEI | Passed | Passed |

Both default launches joined Chunk Map, loaded 117 chunks, rendered at least 1,800 frames and saved. Each completed index took 23 batches. The longest decode batch measured 4 ms. Horizon still sends the full list in one call. That call took 37 to 78 ms in these tests, so slower systems or larger packs may still hit the limit. Existing saves keep their viewer.

[Default test record](../tests/jei-batches.json) / [Original and native comparison](../tests/outlands-compression.json) / [Change viewers](outlands-viewer.md)

### Search and crafting

- **Solo** / Searching for compressed gravel and pressing **+** [filled nine crafting slots](images/outlands-jei-gravel.png). Crafting left 72 of 81 gravel and one compressed block. The items persisted after closing and reopening. The Voidium Pickaxe recipe opened too.
- **Dedicated server** / A non-operator guest searched for [compressed tuff](images/outlands-jei-tuff.png), transferred the ingredients and crafted one block. The server retained 720 of 729 tuff and one compressed block after restart. The guest rebuilt the list on join, after a live reload and on reconnect.

The tests used supplied materials, disposable worlds and Windows loopback multiplayer. They verify those transfers and counts. They do not cover every recipe or longer sessions. The same known [world generation notices](world-checks.md#files-horizon-skips) remain.

## Earlier nine-ZIP installer

**Stock JEI can disappear on reopen.** The native viewer passed this comparison. It requires a trusted Windows build. For stock users, try restarting the game or using the built-in recipe book.

| Full install | New world | Same save after restart |
| --- | --- | --- |
| Stock JEI 0.5.0, 31 WASM modules | Passed | JEI exceeded the 100 ms limit. The game still saved and reported success. |
| Native JEI 0.10.12+foundry.17, 30 WASM modules | Passed | Passed |

Both used all nine ZIPs, the registration companion, all three client extras and seed `4242`. Each launch reported 117 chunks, rendered at least 1,800 frames, joined Chunk Map and saved. All file checks passed. The same [world generation limits](world-checks.md#files-horizon-skips) and 28 Silent’s Gems source warnings appeared throughout. The compatibility ZIP supplies the ore definitions. See [mining results](outlands-mining.md).

The comparison used real Windows clients with simulated launcher instance selection and an existing verified native build. It checks startup and persistence. [Earlier gameplay tests](outlands-viewer.md#what-passed) checked recipe search, transfer, crafting and multiplayer.

## Repeat on Windows

From the repository root, use your prepared nightly directory as the first argument and a new results folder as the second. Run one command at a time.

```powershell
python tools/smoke-outlands.py "PATH_TO_VERSIONS/nightly-2026-12-25-0342a42" default-results --work-dir .
```

The [local AE2 run](../tests/outlands-ae2-smoke.json) loaded 31 WASM modules on each launch, indexed 5,588 recipes in 23 slices both times and saved with zero regions left in the map journal. The [shared CPU tests](outlands-terminal.md#shared-crafting-and-blocked-returns) used a separate dedicated server.

Add `--ae2-terminal` to smoke-test the optional AE2 terminal patch. The file checks require that exact patch before the first launch and after the reopen. The test checks startup, the recipe index, Chunk Map and world saving. Busy crafting CPUs, Pause and Resume, and recipe transfer into an ME terminal require separate gameplay tests.

```powershell
python tools/smoke-outlands.py "PATH_TO_VERSIONS/nightly-2026-12-25-0342a42" ae2-terminal-results --work-dir . --ae2-terminal
```

Use `--ae2-controls` to exercise the [job-specific controls trial](outlands-terminal.md#try-job-specific-controls). The runner patches the same stopped .4 profile to .7, checks .7 and JEI .5 before each launch and after shutdown, then restores and verifies .4. See `ae2_controls_undo` in the [recorded Windows run](../tests/outlands-controls-smoke.json). The Windows run indexed 5,588 recipes on both launches and left zero map regions pending. The [earlier .6 run](../tests/outlands-controls-v6-smoke.json) logged one dropped leave notification on exit after reopening. This checks startup and rollback. The [separate gameplay checks](outlands-terminal.md#what-the-trial-checked) cover actual orders.

```powershell
python tools/smoke-outlands.py "PATH_TO_VERSIONS/nightly-2026-12-25-0342a42" ae2-controls-results --work-dir . --ae2-controls
```

Use the native-viewer command only if you trust the installed native build. Native code runs with your account permissions. Replace `NATIVE_BUILD_TAG` with the folder name printed by the native installer, beginning with `native-0342a42-`. The test checks the build receipt and library hashes before launch.

```powershell
python tools/smoke-outlands.py "PATH_TO_VERSIONS/nightly-2026-12-25-0342a42" native-results --work-dir . --native-jei NATIVE_BUILD_TAG --trust-native-code
```

The tool uses one temporary profile per command, shares cached packages where possible and removes the profile afterwards. It leaves `results.json`, `fresh.log` and, if the world saved, `reopen.log`. Review logs for personal information before sharing. The current test also compares the [fresh HUD defaults](outlands-hud.md) before launch and after both stages. The WASM viewer test requires a complete 5,588-recipe list on each launch. A hook trap fails the test even if the client exits normally. Known file notices are reported separately.

The manual **Flowberry disposable world** workflow offers `outlands`, `outlands-ae2-terminal` and `outlands-ae2-controls` for the three WASM viewer smoke runs. Each uses a fresh results directory on the runner. The workflow also offers the separate `registry` and `experimental-2` tests. [Workflow](../.github/workflows/windows.yml)

## Earlier timing experiment

A local WASM experiment delayed background recipe loading by 80 ticks. Reading 5,501 crafting recipes took 94 ms. Searching and transferring one oak log produced four planks. Loading smaller categories first gave readings of 87, 81, 78 and 103 ms, and the Voidium Pickaxe recipe opened. These are elapsed times. Horizon also measures thread CPU time. All four runs finished, but this sample cannot establish a reliable fix. The current installer instead splits recipe decoding across ticks and retains the original download in the cache.
