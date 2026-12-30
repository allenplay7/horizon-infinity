# Horizon Infinity: Outlands

**Listed release 0.1.0-rc.4** · Minecraft 26.4.1 · [Pack manifest](horizon-modpack.toml) · [SHA-256](../dist/horizon_infinity-0.1.0-rc.4.hpack.sha256)

Explore villages, collect metals from Vast Ores and carry a quarry's worth of stone home in compressed blocks. This standalone edition has 49 pinned packages and six display settings. It needs no native compiler. For machines, quests, Infinity items and world packs, use the separate [full RC3 installer](../docs/setup.md).

## Launcher editions

We maintain three separate launcher IDs. Each edition gets its own settings and saves. The [Plus and Max release candidates](https://github.com/allenplay7/horizon-infinity/releases/tag/launcher-0.1.0-rc.1) are live alongside Outlands following [registry PR #4284](https://github.com/horizon-rust/horizon-mods/pull/4284). The [119-mod launcher trial](max-tab.md) uses a private catalog on the test PC. Its files are unavailable in the default Modpacks tab until the remaining releases are published. The [earlier separate Max installer](../docs/max.md) uses its own profile.

| Search for | Mods | Who should choose it |
| --- | ---: | --- |
| [Horizon Infinity: Outlands](https://playhorizon.dev/mods/horizon_infinity) | 49 | Our most tested launcher edition. Choose this one for a long-running world. |
| [Horizon Infinity: Plus](https://playhorizon.dev/mods/horizon_infinity_plus) | 52 | Outlands with food crates, Silk Touch spawners and craftable Nether Stars. |
| [Horizon Infinity: Max](https://playhorizon.dev/mods/horizon_infinity_max) | 56 | Experimental. Plus with AE2 storage, Chunk Map, Infinity Nexus Core and Regions Unexplored. Try a new test world first. |

The catalog requires published mod versions. [Why Max has fewer mods than Workshop](editions.md#coverage). For a server, match the edition, version and supported engine. The RC4 server instructions here apply only to Outlands.

## Install with Horizon Launcher

1. Open **Mods → Horizon → Modpacks**. Search for **Horizon Infinity**. Choose **Horizon Infinity: Outlands** for the most tested build. The [official listing](https://github.com/horizon-rust/horizon-mods/blob/main/mods/horizon_infinity.toml) now offers **0.1.0-rc.4**. If you see RC2, check whether you are looking at an existing installation. Read [Updating RC2 to RC4](#updating-rc2-to-rc4) before importing over it.
2. Choose **Import as an instance** once. Wait for registration, then check your selected instance and **Installed mods** on Home. The catalog can still show Import at 100%. The [sidebar selection fix](https://github.com/horizon-rust/horizon/pull/30575) is included in 0.2.154. On 0.2.147, scroll down the **Modpacks** page to the installed packs.
3. Check the selected edition before pressing **Play**. On 0.2.147, use **Play** on the installed row because Home can still start the previously selected instance. Use **Minecraft 26.4.1**. Outlands launched on **2026-12-25** (`0342a42`) and **2026-12-28** (`0ee5716`). We tested Plus and Max on the latter build. Start a new world and keep saves from other editions separate.

No Python, script, ZIP or separate installer is needed for a listed pack. A downloaded `.hpack` is a registry archive. The launcher's **Import a pack file** picker accepts different formats.

## Install RC2 on Windows

Prepare the tested nightly **before** importing RC2. Without an installed engine the launcher can reject ClickThrough at the end of the download. If the installed row exists, use its **Play** button. You can also [check RC2 against the original release](https://github.com/allenplay7/horizon-infinity/tree/v0.1.0-rc.2/registry).

## Updating RC2 to RC4

Back up the profile before updating. The launcher reuses the same instance and keeps your settings. In our test it also kept five old mods enabled. For an exact match with an RC4 server, remove **ClickThrough**, **Clumps**, **Item Scroller**, **Nismo's Better Double Doors** and **Right-Click Crops** from the updated Outlands instance in the mod manager. Keep them if you are staying on RC2.

## Windows shortcut

If Home keeps starting the wrong instance, [download the Windows helper](https://github.com/allenplay7/horizon-infinity/raw/refs/heads/main/dist/Horizon-Infinity-RC4-Windows.zip) and extract the whole folder. Close the game and launcher, then double-click **Install Outlands RC4.cmd**. This optional shortcut needs Horizon Launcher and Python 3.11 or later. The Modpacks instructions above work without Python.

The shortcut installs RC4 if absent. If the folder already exists, it checks the files offline. It selects Outlands for Play only after verifying the files and finding exactly one matching launcher instance. Open Horizon Launcher again and check the name on Home. Use nightly `0342a42` with Minecraft 26.4.1.

If the check lists missing, extra, changed or disabled mods, review them in the instance's mod manager. Back up your profile before changing anything. The shortcut leaves RC2, modified profiles and incomplete installations intact. It never deletes a mod or a save.

### Optional Windows checks

These steps are for troubleshooting. With the game closed, run the following in PowerShell to see which instance Play starts and select Outlands if it is installed. Reopen the launcher if Home still shows the previous profile.

```powershell
$launcher = "$env:LOCALAPPDATA/Programs/Horizon Launcher/horizon-launcher.exe"
$rows = & $launcher instance list --json | ConvertFrom-Json
$rows | Select-Object id, selected, home
$packs = @($rows | Where-Object { $_.id -eq "pack:horizon_infinity" })
if ($packs.Count -eq 1 -and $packs[0].kind -eq "pack") {
    & $launcher instance version "pack:horizon_infinity" nightly-2026-12-25-0342a42
    & $launcher instance select "pack:horizon_infinity"
} else {
    Write-Warning "Expected one Outlands instance. Check installed packs in Modpacks."
}
```

[Download and extract the project ZIP](https://github.com/allenplay7/horizon-infinity/archive/refs/heads/main.zip). With Python 3.11 or later, run `python tools/install-registry.py --check` in the project folder to verify the installed RC4 files offline. Append `--select` to make that verified profile the active instance. The tool checks the folder before and after selection. If two copies share the same ID, keep both saves and use **Play** on the intended installed row in Modpacks. On a fresh profile, omit `--check` to install from the official registry. The installer refuses to overwrite an existing profile.

## Host an RC4 server

Install RC4 above and stop the game. Download the [full project ZIP](https://github.com/allenplay7/horizon-infinity/archive/refs/heads/main.zip) and extract it. With Python 3.11 or later, open PowerShell in the extracted project folder and choose a **new** server folder. The following commands use the same drive as the game and link the mod files to save space.

```powershell
$folder = ".\Outlands-RC4"
python tools/stage-registry-server.py $folder --share
```

Wait for **Verified 36 server packages**. The tool checks the installed profile and each archive's declared side. It leaves 13 client-only mods and all HUD settings on the client. With `--share`, edits to a linked archive affect both installations. Omit that option for independent files or a different drive.

Find `horizon-server.exe` in the prepared nightly folder (`nightly-2026-12-25-0342a42`). Replace the example path below. Run setup, review the EULA and choose your allowlist.

```powershell
$server = "D:\Horizon\versions\nightly-2026-12-25-0342a42\horizon-server.exe"
& $server --dir $folder init
```

For a local test, set `bind = "127.0.0.1"` under **[server]** in `Outlands-RC4\server.toml`. Leave the other bind settings alone. Keep `online_mode = true` and `whitelist = true`. Then run the server.

```powershell
& $server --dir $folder run
```

Launch RC4 and connect to `127.0.0.1` with the port you chose. Press **Ctrl+C** in the server console to stop. To check the server mods later, run `python tools/stage-registry-server.py $folder --check`. This checks local files offline and leaves saves and server settings alone.

## Three things to try

- Put glowstone above blackstone at a crafting table to make four lamps.
- Pack nine cobblestone into a VastCompressed block. Put it back in the grid to recover all nine.
- Press **I** to toggle equipment details. Inventory HUD shows equipment wear. The totem count sits near the upper left.

## What passed

**Launcher Play.** With a signed-in Windows launcher we started Outlands from its own instance on both tested builds. Both rendered 117 chunks and saved a new world. The Plus and Max candidates passed an [assisted crafting and restart test](editions.md#testing). [Recorded results](../tests/launcher-editions.json)

**Public RC4 install.** After [registry update #4272](https://github.com/horizon-rust/horizon-mods/pull/4272), stock Windows Launcher 0.2.147 selected RC4 from its public catalog in a clean folder with no prepared engine. Its terminal installer verified 49 archives and applied six settings. The launcher registered one Outlands instance but kept Horizon selected. The shortcut installed and selected a fresh profile and worked again on that profile. A separate reinstall preserved all 23 save files. The server staging tool verified all 36 server packages.

**Survival on the public download.** On seed 1 we harvested oak, made a table and pickaxe, mined nine cobblestone and compressed them. After restarting, the table and inventory matched. Unpacking returned all nine blocks. Both sessions loaded 117 chunks. The second shutdown logged a late disconnect notice. Horizon skipped ten mineshaft start pools. [Results and individual package checks](../tests/registry-rc4.json)

**Earlier RC4 tests.** Launchers 0.2.146 and 0.2.147 accepted a clean install without a prepared engine. Launcher 0.2.146 accepted the new archive through a local test index with the official mod files on an existing RC2 profile as well. Reinstalling left one instance and all 24 saved-world files unchanged. In Survival on build `0342a42`, we mined nine cobblestone, cleared a leaf blocking the table, compressed the stone, saved and reopened the world, then recovered all nine. Two sessions logged a late disconnect notice. [Test record](../tests/registry-rc4.json)

**Dedicated restart.** One allowlisted Survival guest placed a supplied compressed block. After both host and client restarted, the block, exact inventory slots, four XP and position persisted. Both connections recorded zero decode errors. This was a local loopback check.

The [launcher fix](https://github.com/horizon-rust/horizon/pull/30575) addresses the separate selection problem. It needs to reach a launcher release before the sidebar behavior changes.

### RC2 results

[Registry PR #4196](https://github.com/horizon-rust/horizon-mods/pull/4196) merged on 27 December 2026. The official registry download, GitHub release and source build matched byte for byte. Launcher 0.2.136 installed RC2 into two new game folders on one prepared Windows machine. The first used the launcher’s normal Horizon source. The second used the pinned installer. Both matched the 54 archives and six settings. We ran the stock client directly for the following [post-publication tests](../tests/registry-listed.json).

- **Survival from an empty inventory.** On seed 1 we harvested oak, crafted a table and wooden pickaxe, mined nine cobblestone and packed them into one block. The table and inventory survived reopening. Unpacking returned all nine. We used Horizon’s local controls to find blocks, walk, mine and craft. Both solo shutdowns logged a dropped leave notification.
- **Dedicated restart.** Two allowlisted guests on loopback gathered and transferred an oak log. The recipient kept the log and the sender kept a sapling after both rejoined. Host and client counts agreed before shutdown, after reconnect and after walking. The client applied 67 server biome definitions at join.
- **Short performance sample.** Across 25 observations over two minutes with two players, median TPS was 20.002, the highest reported p95 tick time was 8.454 ms and peak sampled server memory was 811 MiB. This included standing still and walking. Some pathfinding attempts timed out. View and simulation distances were both five chunks.

### Repeat the public Survival test

Run the [Windows workflow](../.github/workflows/windows.yml) with `registry` selected, or use the command below on a prepared Windows PC. Substitute the installed nightly folder and a new test folder. The [runner](../tools/smoke-registry.py) downloads the listed pack into fresh game and launcher folders without a prepared engine. It checks for exactly one matching entry in the launcher, records whether it was selected, then runs the prepared stock client twice offscreen. It saves the world, logs and a `survival.json` summary locally. Never point it at a live profile.

```powershell
python tools/smoke-registry.py "D:\Horizon\versions\nightly-2026-12-25-0342a42" ".\RC4-Survival"
```

The RC2 automated replay in another fresh folder also recovered nine cobblestone. Both sessions loaded 117 chunks. The second shutdown logged the same leave warning. This seed-specific check covers early crafting and save persistence.

### Earlier RC2 release tests

Horizon Launcher 0.2.136 installed the archive using a local test index with the public versions and verified file hashes. We checked the exact 54 installed archives and six settings, then used the stock Windows client on Horizon Nightly `0342a42`. The client created a fresh solo world and reopened it. Both runs loaded 117 chunks. The logs showed no errors, WASM traps or stopped groups.

In Survival with supplied ingredients we made lamps, bordered glass, acacia doors and tin rods, then compressed and unpacked cobblestone. A furnace turned rotten flesh into leather. We checked the inventory and furnace again after restarting. We used spectator travel to visit a Badlands village and desert temple. [Test details](../tests/registry-outlands.json)

On a separate loopback server we installed the 40 shared and server packages. One allowlisted local guest crafted four lamps and a compressed block. After restarting both game and server, the guest kept the items and unpacked all nine cobblestone. We supplied the materials.

Two allowlisted guests then shared a barrel. One compressed nine cobblestone and the other unpacked the block. Both tried to withdraw the same four lamps six times before a restart and six times after it. Exactly one guest received them each time. Both clients and the server agreed on the final counts. [Two-player results](../tests/registry-outlands.json#L321)

Before publication we also ran the [preview installer](../tools/install-registry.py) in an empty Windows profile using the public download links. All 54 packages and six initial settings matched. Repeating the install stopped before overwriting the profile. The offline check kept the edited totem position and a save marker intact. The isolated launcher reached the Microsoft sign-in requirement. The gameplay tests used the prepared game client directly.

## Known limits

- Horizon skipped ten Repurposed Structures mineshaft pools and one Better Desert Temples doorway pool. Layouts can be incomplete.
- RC1’s JEI viewer hit the 100 ms limit during a multiplayer join. RC2 leaves it out. Use the crafting table’s recipe book. [Full installer viewer fixes](../docs/outlands-smoke.md)
- The full installer supplies fixes for machine drops, transfers, storage and map loading that a registry pack cannot install as world overrides. RC4 leaves those affected machines and map out. Horizon also skipped the Silent’s Gems ore files in an earlier trial, so that package is absent.
- Check server rules for inventory helpers, vein mining and zoom. The two-player tests used local guests on one Windows PC. We started a separate server with account verification enabled. Authenticated joins, internet play, larger groups, long sessions, full progression and other platforms remain untested.

## Reproduce the archive

Run `python tools/build-registry.py --check` from the project root with Python 3.11 or later. Add `--index PATH_TO_INDEX_JSON` to verify pins against a downloaded [Horizon index](https://horizon-rust.github.io/horizon-mods/index.json). Omit `--check` to build. The archive contains [the manifest](horizon-modpack.toml) and six individual values from [settings.json](settings.json). It contains no mod packages or game files.

The [MIT license](LICENSE) applies to the original registry pack manifest, settings and original project icon in this directory. The manifest carries the full notice. The [project license](../LICENSE) also covers original Infinity module material within its stated scope; third-party material and separately licensed code retain their own terms.

The registry checker at `ee172b7b26ebc080a62d0914363e5e3c4de68c84` passed archive, registry review and registry check.

From a Git checkout, run `python tools/verify-registry-release.py --require-listed` to compare the source build, committed archives, GitHub assets, live listing, dependency list and Horizon download. The daily check requires this version to stay listed.

## Included mods

### Shared (34)

| Mod | Version |
| --- | --- |
| [Additional Lights](https://github.com/horizon-rust/horizon-mods/blob/main/mods/additional_lights.toml) | 3.1.5 |
| [YUNG's Better Desert Temples](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterdeserttemples.toml) | 0.2.4 |
| [YUNG's Better Nether Fortresses](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterfortresses.toml) | 0.2.4 |
| [YUNG's Better Jungle Temples](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterjungletemples.toml) | 0.2.0 |
| [YUNG's Better Ocean Monuments](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betteroceanmonuments.toml) | 0.2.2 |
| [YUNG's Better Strongholds](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterstrongholds.toml) | 0.2.6 |
| [YUNG's Better Witch Huts](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterwitchhuts.toml) | 0.2.0 |
| [Crystalix](https://github.com/horizon-rust/horizon-mods/blob/main/mods/crystalix.toml) | 0.2.3 |
| [Day Counter](https://github.com/horizon-rust/horizon-mods/blob/main/mods/day_counter.toml) | 1.0.0 |
| [Factory Blocks](https://github.com/horizon-rust/horizon-mods/blob/main/mods/factory_blocks.toml) | 1.4.2 |
| [Flesh to Leather](https://github.com/horizon-rust/horizon-mods/blob/main/mods/flesh_to_leather.toml) | 1.0.0 |
| [Vein Miner](https://github.com/horizon-rust/horizon-mods/blob/main/mods/gearbox_veinminer.toml) | 0.1.3 |
| [Karak Tea](https://github.com/horizon-rust/horizon-mods/blob/main/mods/karak_house.toml) | 0.2.0 |
| [Kotost Mage Items](https://github.com/horizon-rust/horizon-mods/blob/main/mods/kotost_mage_items.toml) | 0.6.2 |
| [Macaw's Doors](https://github.com/horizon-rust/horizon-mods/blob/main/mods/mcwdoors.toml) | 0.1.0 |
| [Macaw's Fences and Walls](https://github.com/horizon-rust/horizon-mods/blob/main/mods/mcwfences.toml) | 1.0.1 |
| [Macaw's Paths and Pavings](https://github.com/horizon-rust/horizon-mods/blob/main/mods/mcwpaths.toml) | 0.1.0 |
| [Macaw's Trapdoors](https://github.com/horizon-rust/horizon-mods/blob/main/mods/mcwtrpdoors.toml) | 1.1.5 |
| [MoStructures](https://github.com/horizon-rust/horizon-mods/blob/main/mods/mostructures.toml) | 0.1.1 |
| [MVS - Moog's Voyager Structures](https://github.com/horizon-rust/horizon-mods/blob/main/mods/mvs.toml) | 0.1.0 |
| [Papillon Combat Animations](https://github.com/horizon-rust/horizon-mods/blob/main/mods/papillon_combat.toml) | 1.1.0 |
| [Papillon Compass](https://github.com/horizon-rust/horizon-mods/blob/main/mods/papillon_compass.toml) | 1.0.0 |
| [Repurposed Structures](https://github.com/horizon-rust/horizon-mods/blob/main/mods/repurposed_structures.toml) | 0.1.11 |
| [Salvage](https://github.com/horizon-rust/horizon-mods/blob/main/mods/salvage.toml) | 1.2.0 |
| [Simply Light](https://github.com/horizon-rust/horizon-mods/blob/main/mods/simplylight.toml) | 0.2.3 |
| [Underground Villages Mod](https://github.com/horizon-rust/horizon-mods/blob/main/mods/underground_villages.toml) | 0.1.2 |
| [useful armory](https://github.com/horizon-rust/horizon-mods/blob/main/mods/useful_armory.toml) | 0.1.6 |
| [Vast Compressed](https://github.com/horizon-rust/horizon-mods/blob/main/mods/vastcompressed.toml) | 0.1.1 |
| [Vast Depths](https://github.com/horizon-rust/horizon-mods/blob/main/mods/vastdepths.toml) | 0.4.2 |
| [Vast Ores](https://github.com/horizon-rust/horizon-mods/blob/main/mods/vastores.toml) | 0.4.1 |
| [Vast Unify](https://github.com/horizon-rust/horizon-mods/blob/main/mods/vastunify.toml) | 0.1.0 |
| [More Villages](https://github.com/horizon-rust/horizon-mods/blob/main/mods/villages.toml) | 1.0.0 |
| [Wild Ruins](https://github.com/horizon-rust/horizon-mods/blob/main/mods/wildruins.toml) | 1.0.0 |
| [Xtones Reworked](https://github.com/horizon-rust/horizon-mods/blob/main/mods/xtonesreworked.toml) | 1.1.1-1.21.1 |

### Client only (13)

| Mod | Version |
| --- | --- |
| [AppleSkin +](https://github.com/horizon-rust/horizon-mods/blob/main/mods/appleskin_plus.toml) | 2.0.1 |
| [Better Ping Display](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterpingdisplay.toml) | 1.0.2 |
| [Block Meter](https://github.com/horizon-rust/horizon-mods/blob/main/mods/blockmeter.toml) | 0.1.0 |
| [Boat Item View](https://github.com/horizon-rust/horizon-mods/blob/main/mods/boatiview.toml) | 1.0.3 |
| [Enchantment Descriptions](https://github.com/horizon-rust/horizon-mods/blob/main/mods/ench_desc.toml) | 1.0.5 |
| [FPS Counter](https://github.com/horizon-rust/horizon-mods/blob/main/mods/fps_overlay.toml) | 3.0.4 |
| [Inventory HUD Next](https://github.com/horizon-rust/horizon-mods/blob/main/mods/inventory_hud_next.toml) | 1.0.0 |
| [Particle Rain (unofficial port)](https://github.com/horizon-rust/horizon-mods/blob/main/mods/particlerain.toml) | 0.1.0 |
| [Shulker Box Tooltip](https://github.com/horizon-rust/horizon-mods/blob/main/mods/shulkerboxtooltip_hzn.toml) | 1.0.3 |
| [Smooth Swapping](https://github.com/horizon-rust/horizon-mods/blob/main/mods/smooth_swapping.toml) | 1.0.0 |
| [SnapLook](https://github.com/horizon-rust/horizon-mods/blob/main/mods/snaplook.toml) | 0.1.1 |
| [Totem Counter](https://github.com/horizon-rust/horizon-mods/blob/main/mods/totemcounter.toml) | 1.1.8 |
| [Zoom](https://github.com/horizon-rust/horizon-mods/blob/main/mods/zoom.toml) | 3.0.5 |

### Server only (2)

| Mod | Version |
| --- | --- |
| [AutoPickup](https://github.com/horizon-rust/horizon-mods/blob/main/mods/autopickup.toml) | 1.4.21 |
| [Librarian Filter](https://github.com/horizon-rust/horizon-mods/blob/main/mods/librarian_filter.toml) | 0.1.0 |
