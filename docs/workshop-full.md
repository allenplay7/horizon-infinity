# Outlands with Workshop

[Install the regular pack](setup.md) · [Build Workshop](combined.md#prepare-the-files) · [Per-mod checks](workshop-coverage.md) · [Pinned packages](../pack/workshop-outlands.json) · [Test results](../tests/workshop-full.json)

**This Windows option combines the Outlands fixes with Workshop, Harvest and Automation.** It needs the trusted native Workshop engine. Both roles share 33 native projects and 71 archives. The client adds 15 more archives. Each world gets the same 13 ZIPs.

**[Repair Builder quarries](#prevent-duplicate-quarry-drops) before using them on shared worlds.** Partial storage space can cause repeated item drops.

Use a new **InfinityHarvest** world. Never point this installer at an existing save. The regular Outlands installer remains the simpler choice if you don't want to compile and trust native code.

**Already installed Workshop?** [Repair the existing installation](workshop-terminal.md#update-workshop) for the [AE2 pickaxe repair](outlands-drops.md#recover-ae2-machines-with-a-pickaxe), terminal and JEI changes. This also updates [DimStorage](workshop-dimensional.md). Older builds can delete or duplicate items across dimensions.

## Install before the first launch

Follow the [Windows prerequisites](setup.md#install-on-windows), close Horizon and keep the project and game on the same drive. Native code runs with your Windows account permissions. Horizon remembers that permission in this launcher.

```powershell
python tools/install.py --workshop --trust-native-code
```

For [ATM10 seed drops](workshop-field.md#match-atm10-seed-drops), add `--atm-seeds` to that command before the first installation. All players and the host should make the same choice. The one-seed build keeps bonus essence. Existing installations keep their original behavior.

The installer reuses a matching engine after checking its build receipt and libraries. Otherwise the launcher needs to compile the 33 projects. Allow time for the first build. If the Nether Trials download fails, supply the [original file](nether-trials.md) with `--atm-structures PATH_TO_JAR`. Use `--reuse-structures PATH_TO_DATAPACKS` if you already have both converted ZIPs. A separate pinned SDK folder can be supplied with `--sdk PATH_TO_SDK`.

- **Play solo** with the printed PowerShell command. Keep its explicit `--version` and `--world InfinityHarvest`. The installer restores the previously selected profile.
- **Host locally** using the printed `Workshop/server` directory inside the new instance. Follow [Horizon's server guide](https://github.com/horizon-rust/horizon/blob/0342a42/docs/hosting.md) for the EULA and supervisor. The server starts only when you run it. Its settings use loopback and require authentication.
- **Check a stopped installation** with `python tools/install.py --check-workshop`. It checks the pinned packages, libraries, enabled resource packs, both worlds' ZIPs and local server settings. It prints the play command again. If the check fails, keep the save closed and correct the reported issue. The installer refuses to replace a populated profile.
- **Retry an interrupted build** by running the install command again. The installer can resume with its own empty pending instance. Leave any existing worlds in place.

### Manual setup for a separate test folder

Skip these steps if you used the main installer.

1. [Stage Workshop with Outlands](combined.md#prepare-the-files) using `--outlands`. Build and [bind the verified engine](combined.md#build-and-verify). Fresh stages include the [Lootr fix](#personal-loot). Rebuild if your engine predates it. An engine is reusable only when all 33 project hashes match.
2. With both programs closed, run the command below from the project directory. Use the original stage, before any optional steps. Keep the project cache and stage on the same drive.

```powershell
python tools/complete-workshop.py .\trial --apply
```

3. Open **InfinityHarvest** in `trial/client` for solo play or use the matching server in `trial/server`. Keep the generated `workshop-outlands.json` with your stage. Follow the [hosting steps](combined.md#build-and-verify) for the server.

Omit `--apply` to preview. The preview can populate the download cache. It leaves both profiles untouched. If you already have verified local Warship and Nether Trials ZIPs, add `--reuse-structures PATH_TO_DATAPACKS` to reuse them. For a stopped installation, run the following to check package hashes, native libraries, client resource packs and both sets of world ZIPs.

```powershell
python tools/complete-workshop.py .\trial --check
```

## AE2 crafting controls

Fresh installations use AE2 `+infinity.4`. The [optional controls repair](workshop-terminal.md#try-job-specific-controls) adds job-specific CPU buttons and recovery for a cancelled order that stayed paused. Match the version on every computer.

## Salt and brine

[Turn one mined salt rock into two Mekanism salt](workshop-salt.md). The Workshop repair also adds the block tag for both salt ore variants used by the Nexus Miner.

## Mekanism upgrade settings

The standard Workshop multiplier is **10**. An optional local build supports ATM10’s **16** on the host. With one Speed Upgrade, an Enrichment Chamber takes 141 powered ticks instead of 149. [Machine costs and two-player test](atm-settings.md#enrichment-chamber-test)

Use the same native build for the host and every player. Close Workshop and the dedicated server, finish active recipes and empty the affected power buffers before changing builds. Keep a backup of your world. The option requires the exact local `mekanism-0.4.0+hz.0342a42.hmod` built with `python tools/package.py` at port commit `614ef1a3d5898d3bdaecd5eeb2ce1b116023b15d`. It is a development build. It is not bundled in the registry pack. The stock archive has the same filename. The installer verifies the [archive, source and SDK usage hashes](../tools/workshop-mekanism.py).

For a new installation add `--mek-upgrades PATH_TO_HMOD` to the Workshop install command. For an existing installation, use the following commands from the pack repository, replacing the archive path with yours.

```powershell
python tools/repair-workshop.py --trust-native-code --mek-upgrades "C:\path\to\mekanism-0.4.0+hz.0342a42.hmod"
python tools/install.py --check-workshop
```

Check the reported solo and dedicated multipliers before opening the world. The host reads `serverconfig/mekanism/upgrades.json` inside its world first, then `config/mekanism/upgrades.json` in its game directory. These files take effect at world load. The option writes `{"maxUpgradeMultiplier":16}` only when no setting exists. It stops if the effective value conflicts. The port accepts integers from 1 to 16 and defaults to 10 when both files are absent. You can select 10 with the configurable build installed. A normal repair preserves the selected build.

## Prevent duplicate quarry drops

Use **the same build on every guest and the host**. [RFTools Builder 0.2.39 can duplicate items](limitations.md#quarry-output-in-workshop) if only part of a harvest fits. The optional repair checks space for every drop across both containers before completing a harvest.

- **New Workshop**. Add `--safe-quarry` to the install command above. You can combine it with `--atm-seeds`.
- **Existing Workshop**. Stop the game and server. Back up the profile and world first. Run the repair command below. The repair applies outstanding [Workshop fixes](workshop-terminal.md#update-workshop). It keeps your seed setting unless you add [`--atm-seeds`](workshop-field.md#match-atm10-seed-drops). It cannot identify extra items already in storage.

```powershell
python tools/repair-workshop.py --trust-native-code --safe-quarry
python tools/install.py --check-workshop
```

Check that the verifier reports **verified output rollback**. If it says **standard**, leave quarries off. The first repair may compile a native engine. The [installer patch](../tools/workshop-quarry.py) applies to the exact [0.2.39 sources](https://github.com/AdLf0208/rftools_builder/commit/5d155b08c0e7686a7074815256a8e036f697c297) and verifies the result.

**Dedicated test with both options enabled.** A guest saw 63 books in a full barrel with one book of space. That count held across a host restart. Freeing another slot brought it to 66 once. A pair of barrels with one space each both held until a third space opened. A Diamond crop produced nothing while blocked for 160 ticks. With room for two drops it yielded one seed and one essence. [Recorded results](../tests/workshop-quarry.json)

A guest switched the clearing card to **Silk Touch** and then **Fortune**. Both modes waited without spending FE against full barrels. Freeing one space let Silk Touch collect one stone for 4,500 FE and Fortune turn one gravel into one flint for 1,800 FE.

With a hopper draining the lower barrel, Fortune waited until all three books from a shelf would fit. The total across both barrels, hopper and receiving chest went from 127 to 130. A second blocked shelf survived a chunk unload. It cleared once for another three books. The stopped save held 133 books. Each shelf cost 3,000 FE.

The dedicated tests used a private local server. The Builder and target shared a chunk. Separate chunk boundaries, rejected block changes and the standard seed setting still need gameplay checks.

## What it combines

| Feature | Included |
| --- | --- |
| Machinery | [Miner inventory fixes](outlands-drops.md), [coal-powered Refined Storage and Importer overflow protection](outlands-power.md), Certus Quartz mining and 501 block drops |
| Survival | AutoPickup in solo and multiplayer, [ten ATM10 Mekanism ore bands](../integrations/materials/README.md#atm10-ore-settings) and the matching Capstone dependency |
| Crafting | Compact Blocks, 102 stonecutter exchanges and the [Valor Core recipe](late-crafts.md) in one shared recipe ZIP |
| Exploration | [Warship, Nether Trials and Small Structures](structures.md) alongside the Workshop world packs |
| Interface | [Chunk Map folder scans](map-recovery.md), [WAILA replies](outlands-multiplayer.md#block-details-after-a-disconnect), FPS Overlay, Particle Rain, Smooth Swapping and Workshop's native JEI |

The installer checks the assembled files against a reviewed list before publishing both profiles together. It uses hard links for large archives. A failed input check leaves the old pair in place. Existing worlds cannot be upgraded by this command. Avoid running the older individual recipe, ore or structure steps on top of this setup.

## What passed

The main installer registered a fresh test instance, kept the previous selection and reused `native-0342a42-f96dd67b88d2`. The installed receipt matched the [two-player build](workshop-pair.md). A second install was refused. We checked the SDK and structure downloads separately. The automated installer tests simulate first compilation and recovery from an interrupted build.

The isolated launcher had no signed-in account, so we opened the installed world directly with the pinned client. On seed 4242 the game reported vanilla and all 13 world ZIPs enabled. The inventory showed 93 JEI pages. After rejoining, the player received three Mekanism osmium ingots and the game counted all three. The stopped profile passed verification, including 35 native libraries. Signed-in launcher play and a fresh compilation through this installer still need a live test.

[Two simultaneous guests](workshop-pair.md) shared an EnderStorage stack through 16 contested withdrawals and a server restart. Their Lootr chest kept separate slots and claim counts. **Empty your cursor before leaving.** A held stack dropped on disconnect and the other guest could collect it.

A [basic reactor](workshop-reactor.md) supplied an RFTools Builder with 1,500 FE for three placements. The job and a Powah cell holding 55,125 FE survived a full solo restart.

In Windows tests, a solo player and one non-operator guest each mined an amethyst cluster from about four blocks away with an iron pickaxe. AutoPickup collected four shards. Each broke a loaded Compact Miner and got one machine and all 13 flint. We supplied the test equipment and blocks. The solo save reopened with those items, 12 emeralds in a chest and a powered Controller.

The guest stored 11 AE2 Certus Quartz Crystals and the Compact Miner in a 64k disk. After a dedicated server restart the guest took back exactly those items. The disk was empty. The Controller stayed at 200 energy with the Miner below it. Both worlds unlocked the replacement Valor Core recipe.

![The powered Grid holds 11 Certus Quartz Crystals and one Compact Miner after restarting](images/workshop-grid-restart.png)

Storage Delight reported 169 catalog entries through `/storagedelight client` while connected to the server. The guest placed 13 flint in an oak drawer, rejoined six times and withdrew all 13. WAILA read the drawer after each rejoin.

[More gameplay checks](workshop-play.md) cover the Wearable Lantern, Crafting Pad, Mekanism quests, shared EnderStorage chests, Inferium and power. For a lit lantern, turn on **Dynamic lights** in Video Settings → Quality. Harvest mature Inferium by breaking it and replanting the dropped seed.

[Grow Inferium and craft seeds](workshop-field.md) with wheat and Inferium Essence. Keep the [reactor output slot](workshop-reactor.md#collect-cyanite-from-a-solid-access-port) clear to collect Cyanite.

[Automate iron smelting](workshop-smelter.md) with four XNet channels. The offline planner in `docs/smelter.html` gives the wiring and commands for your coordinates.

**Going to the End?** Bring trapdoors and building blocks. [See how to get back if a pearl stalls](workshop-end.md).

## Personal loot

New `--outlands` stages fetch [the tested Lootr source](https://github.com/allenplay7/lootr-horizon/commit/c5036f92debfb4975c3abc904b18ec9b5633e6c5) and check the [source hashes](../pack/workshop-lootr.json) before the native build. Existing stages retain the version they were built with. The original and revised builds use the same mod version string, so the installer checks the source as well.

On a fresh Windows server with all 13 world packs enabled, one Survival guest claimed 100 containers. After a data reload, another guest opened the same chest, trapped chest, barrel and shulker box. After a restart, all 104 saved claims matched and the two counters were still 100 and 4.

| Guest | Lootr advancements | Frontier milestones |
| --- | --- | --- |
| First | Root, all four container types and 10, 25, 50, 100 | 1, 10, 25, 50, 100 |
| Second | Root and all four container types | 1 |

A third guest tested an override. The replacement advancement stayed locked until we disabled the test pack. Reopening the chest then awarded the original badge without incrementing the count. [Test procedure](https://github.com/allenplay7/lootr-horizon/blob/4b6f937/docs/QA-ADVANCEMENT-ADMISSION-0342A42.md) · [Recorded results](../tests/workshop-lootr.json)

These guests joined one at a time over loopback. We supplied the containers and used vanilla dungeon loot tables. We verified saved progress. On-screen toasts remain untested. Previously earned counts do not grant missed Lootr milestones retroactively.

## Startup and graphics

Two [dedicated sessions](../tests/workshop-startup.json) logged **zero errors** on Windows. The earlier builds logged 16, then seven after the Lootr fix. The client now loads the six layered texture sources through **infinity-layers.zip**. The ZIP also fixes [Blue Crystalite](workshop-reactor.md#blue-crystalite) and [cinnamon saplings](workshop-checks.md#cinnamon-saplings-and-xnet-blocks). Keep it enabled with the ElevatorID and XNet resource packs. The new build needs the [four revised native source hashes](../pack/workshop-layers.json). Use the engine built from the same stage as your client and server.

The installer also puts the [tested Valor Core recipe](late-crafts.md#vast-star) into the local Vast Star archive on both sides. A guest crafted one core and kept it through restart. We rechecked all 104 Lootr claims. The solo world reopened with the Compact Miner, 13 flint and four amethyst shards in the player's inventory, 12 emeralds in a chest and 200 energy in the Controller.

[Texture sample and log check](workshop-checks.md#textures) · [Per-mod results](workshop-coverage.md)

## Known issues

- Opening the first inventory after joining took about eight seconds in this test. On a 1152 × 720 window, **GUI Scale 2** separated the status icon from the minimap. Automatic scale put them against each other.
- The two dedicated logs contained 55 and 53 warnings, including unsupported world-generation data and messages from the isolated offline test. The earlier client also warned about Storage Delight command registration.
- Horizon compared 142 biome records at login. [Biome IDs and ore locations matched](workshop-terrain.md) across 147 pairs of chunks on one seed. Some vanilla blocks differed. Some [world data](limitations.md) is skipped. A late local leave notification appeared after the map finished saving. No WASM groups stopped during this trial.
- The disk and Controller test used one local guest. The [two-guest Workshop checks](workshop-pair.md) cover linked chests and private loot. Long sessions, internet play and a complete Survival route remain unverified. [Regular Outlands multiplayer](outlands-multiplayer.md)
