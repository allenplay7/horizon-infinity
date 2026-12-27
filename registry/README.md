# Horizon Infinity: Outlands

**Registry release candidate 0.1.0-rc.2** · Minecraft 26.4.1 · [Download the .hpack](https://github.com/allenplay7/horizon-infinity/releases/download/v0.1.0-rc.2/horizon_infinity-0.1.0-rc.2.hpack) · [SHA-256](../dist/horizon_infinity-0.1.0-rc.2.hpack.sha256)

This is the standalone exploration and building edition. Start a new world. Look for a village, collect metals from Vast Ores and bring your materials home in compressed blocks. The launcher downloads 54 pinned registry packages. You don’t need a native compiler.

## Install RC2 on Windows

1. Prepare **Minecraft 26.4.1** with **Horizon Nightly 2026-12-25** (`0342a42`) in Horizon Launcher and sign in with your Minecraft account.
2. In the mod browser choose **Horizon** as the source, open **Modpacks** and install **Horizon Infinity: Outlands** version **0.1.0-rc.2**. [Official listing](https://github.com/horizon-rust/horizon-mods/blob/main/mods/horizon_infinity.toml)
3. Play the separate `horizon_infinity` profile on that nightly and create a **new world**. Keep other editions and their saves in their own profiles.

If you already have RC2, keep that installation. To check it offline, [download and extract the current project ZIP](https://github.com/allenplay7/horizon-infinity/archive/refs/heads/main.zip). In PowerShell, from the folder containing `tools`, run `python tools/install-registry.py --check` using Python 3.11 or later. This leaves personal settings alone.

**PowerShell install.** For a fresh profile, the following launcher commands use the official registry. Check the version in the install result before playing.

```powershell
$launcher = "$env:LOCALAPPDATA/Programs/Horizon Launcher/horizon-launcher.exe"
& $launcher mods install horizon_infinity --source horizon --json | Out-Host
& $launcher modpack play horizon_infinity --version nightly-2026-12-25-0342a42
```

For an install pinned to RC2, run `python tools/install-registry.py` from the current ZIP instead. It refuses existing profiles, limits one launcher command to the official RC2 record and its 54 pinned downloads, and verifies the installed archive, mods and six initial settings. It downloads about 103 MiB. Use `--launcher "D:\path\to\horizon-launcher.exe"` for a custom launcher location.

**ClickThrough error.** An empty launcher home with no installed engine rejected ClickThrough for removed clipboard calls. The same launcher installed the pack in a fresh game folder with the prepared engine available. Check the build and preparation before retrying. Keep the pack pins intact.

**Already using Workshop or Experimental 4?** Keep those worlds on their original profiles. This candidate has its own ID and omits the full installer’s machines, quest lines, world packs and private compatibility changes. Use [the full installer](../docs/setup.md) for those features.

## Host an RC2 server

Install RC2 above and stop the game. Download the current project ZIP linked above and extract it. With Python 3.11 or later, open PowerShell in the extracted project folder and choose a **new** server folder. The following commands use the same drive as the game and link the mod files to save space.

```powershell
$folder = ".\Outlands-RC2"
python tools/stage-registry-server.py $folder --share
```

Wait for **Verified 40 server packages**. The tool checks the installed profile and each archive's declared side. It leaves 14 client-only mods and all HUD settings on the client. With `--share`, edits to a linked archive affect both installations. Omit that option for independent files or a different drive.

Find `horizon-server.exe` in the prepared nightly folder (`nightly-2026-12-25-0342a42`). Replace the example path below. Run setup, review the EULA and choose your allowlist.

```powershell
$server = "D:\Horizon\versions\nightly-2026-12-25-0342a42\horizon-server.exe"
& $server --dir $folder init
```

For a local test, set `bind = "127.0.0.1"` under **[server]** in `Outlands-RC2\server.toml`. Leave the other bind settings alone. Keep `online_mode = true` and `whitelist = true`. Then run the server.

```powershell
& $server --dir $folder run
```

Launch RC2 and connect to `127.0.0.1` with the port you chose. Press **Ctrl+C** in the server console to stop. To check the server mods later, run `python tools/stage-registry-server.py $folder --check`. This checks local files offline and leaves saves and server settings alone.

## Three things to try

- Put glowstone above blackstone at a crafting table to make four lamps.
- Pack nine cobblestone into a VastCompressed block. Put it back in the grid to recover all nine.
- Press **I** to toggle equipment details. Inventory HUD shows equipment wear. The totem count sits near the upper left.

## What passed

[Registry PR #4196](https://github.com/horizon-rust/horizon-mods/pull/4196) merged on 27 December 2026. The official registry download, GitHub release and source build matched byte for byte. Launcher 0.2.136 installed RC2 into two new game folders on one prepared Windows machine. The first used the launcher’s normal Horizon source. The second used the pinned installer. Both matched the 54 archives and six settings. We ran the stock client directly for the following [post-publication tests](../tests/registry-listed.json).

- **Survival from an empty inventory.** On seed 1 we harvested oak, crafted a table and wooden pickaxe, mined nine cobblestone and packed them into one block. The table and inventory survived reopening. Unpacking returned all nine. We used Horizon’s local controls to find blocks, walk, mine and craft. Both solo shutdowns logged a dropped leave notification.
- **Dedicated restart.** Two allowlisted guests on loopback gathered and transferred an oak log. The recipient kept the log and the sender kept a sapling after both rejoined. Host and client counts agreed before shutdown, after reconnect and after walking. The client applied 67 server biome definitions at join.
- **Short performance sample.** Across 25 observations over two minutes with two players, median TPS was 20.002, the highest reported p95 tick time was 8.454 ms and peak sampled server memory was 811 MiB. This included standing still and walking. Some pathfinding attempts timed out. View and simulation distances were both five chunks.

### Repeat the Survival test

Run the [Windows workflow](../.github/workflows/windows.yml) with `registry` selected, or use the command below on a prepared Windows PC. Substitute the installed nightly folder and a new test folder. The [runner](../tools/smoke-registry.py) downloads the listed pack in isolation and uses the stock client twice. It saves the world, logs and a `survival.json` summary locally. Never point it at a live profile.

```powershell
python tools/smoke-registry.py "D:\Horizon\versions\nightly-2026-12-25-0342a42" ".\RC2-Survival"
```

The automated replay in another fresh folder also recovered nine cobblestone. Both sessions loaded 117 chunks. The second shutdown logged the same leave warning. This seed-specific check covers early crafting and save persistence.

### Earlier release tests

Horizon Launcher 0.2.136 installed the archive using a local test index with the public versions and verified file hashes. We checked the exact 54 installed archives and six settings, then used the stock Windows client on Horizon Nightly `0342a42`. The client created a fresh solo world and reopened it. Both runs loaded 117 chunks. The logs showed no errors, WASM traps or stopped groups.

In Survival with supplied ingredients we made lamps, bordered glass, acacia doors and tin rods, then compressed and unpacked cobblestone. A furnace turned rotten flesh into leather. We checked the inventory and furnace again after restarting. We used spectator travel to visit a Badlands village and desert temple. [Test details](../tests/registry-outlands.json)

On a separate loopback server we installed the 40 shared and server packages. One allowlisted local guest crafted four lamps and a compressed block. After restarting both game and server, the guest kept the items and unpacked all nine cobblestone. We supplied the materials.

Two allowlisted guests then shared a barrel. One compressed nine cobblestone and the other unpacked the block. Both tried to withdraw the same four lamps six times before a restart and six times after it. Exactly one guest received them each time. Both clients and the server agreed on the final counts. [Two-player results](../tests/registry-outlands.json#L321)

Before publication we also ran the [preview installer](../tools/install-registry.py) in an empty Windows profile using the public download links. All 54 packages and six initial settings matched. Repeating the install stopped before overwriting the profile. The offline check kept the edited totem position and a save marker intact. The isolated launcher reached the Microsoft sign-in requirement. The gameplay tests used the prepared game client directly.

## Known limits

- Horizon skipped ten Repurposed Structures mineshaft pools and one Better Desert Temples doorway pool. Layouts can be incomplete.
- RC1’s JEI viewer hit the 100 ms limit during a multiplayer join. RC2 leaves it out. Use the crafting table’s recipe book. [Full installer viewer fixes](../docs/outlands-smoke.md)
- The full installer supplies fixes for machine drops, transfers, storage and map loading that a registry pack cannot install as world overrides. This candidate leaves those affected machines and map out. Horizon also skipped the Silent’s Gems ore files in an earlier trial, so that package is absent.
- Check server rules for inventory helpers, vein mining and zoom. The two-player tests used local guests on one Windows PC. We started a separate server with account verification enabled. Authenticated joins, internet play, larger groups, long sessions, full progression and other platforms remain untested.

## Reproduce the archive

Run `python tools/build-registry.py --check` from the project root with Python 3.11 or later. Add `--index PATH_TO_INDEX_JSON` to verify pins against a downloaded [Horizon index](https://horizon-rust.github.io/horizon-mods/index.json). Omit `--check` to build. The archive contains [the manifest](horizon-modpack.toml) and six individual values from [settings.json](settings.json). It contains no mod packages or game files.

The [MIT license](LICENSE) applies to the original registry pack manifest, settings and original project icon in this directory. The manifest carries the full notice. Other project code and all third-party mods retain their own terms.

The registry checker at `ee172b7b26ebc080a62d0914363e5e3c4de68c84` passed archive, registry review and registry check.

From a Git checkout, run `python tools/verify-registry-release.py --require-listed` to compare the source build, committed archives, GitHub assets, live listing, dependency list and Horizon download. The daily check requires this version to stay listed.

## Included mods

### Shared (38)

| Mod | Version |
| --- | --- |
| [Additional Lights](https://github.com/horizon-rust/horizon-mods/blob/main/mods/additional_lights.toml) | 3.1.5 |
| [YUNG's Better Desert Temples](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterdeserttemples.toml) | 0.2.4 |
| [YUNG's Better Nether Fortresses](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterfortresses.toml) | 0.2.4 |
| [YUNG's Better Jungle Temples](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterjungletemples.toml) | 0.2.0 |
| [YUNG's Better Ocean Monuments](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betteroceanmonuments.toml) | 0.2.2 |
| [YUNG's Better Strongholds](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterstrongholds.toml) | 0.2.6 |
| [YUNG's Better Witch Huts](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterwitchhuts.toml) | 0.2.0 |
| [ClickThrough](https://github.com/horizon-rust/horizon-mods/blob/main/mods/clickthrough.toml) | 0.3.1 |
| [Clumps](https://github.com/horizon-rust/horizon-mods/blob/main/mods/clumps.toml) | 26.3.2 |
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
| [Nismo's Better Double Doors](https://github.com/horizon-rust/horizon-mods/blob/main/mods/nismos_better_double_doors.toml) | 1.0.1 |
| [Papillon Combat Animations](https://github.com/horizon-rust/horizon-mods/blob/main/mods/papillon_combat.toml) | 1.1.0 |
| [Papillon Compass](https://github.com/horizon-rust/horizon-mods/blob/main/mods/papillon_compass.toml) | 1.0.0 |
| [Repurposed Structures](https://github.com/horizon-rust/horizon-mods/blob/main/mods/repurposed_structures.toml) | 0.1.11 |
| [Right-Click Crops](https://github.com/horizon-rust/horizon-mods/blob/main/mods/right_click_crops.toml) | 2.0.1 |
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

### Client only (14)

| Mod | Version |
| --- | --- |
| [AppleSkin +](https://github.com/horizon-rust/horizon-mods/blob/main/mods/appleskin_plus.toml) | 2.0.1 |
| [Better Ping Display](https://github.com/horizon-rust/horizon-mods/blob/main/mods/betterpingdisplay.toml) | 1.0.2 |
| [Block Meter](https://github.com/horizon-rust/horizon-mods/blob/main/mods/blockmeter.toml) | 0.1.0 |
| [Boat Item View](https://github.com/horizon-rust/horizon-mods/blob/main/mods/boatiview.toml) | 1.0.3 |
| [Enchantment Descriptions](https://github.com/horizon-rust/horizon-mods/blob/main/mods/ench_desc.toml) | 1.0.5 |
| [FPS Counter](https://github.com/horizon-rust/horizon-mods/blob/main/mods/fps_overlay.toml) | 3.0.4 |
| [Inventory HUD Next](https://github.com/horizon-rust/horizon-mods/blob/main/mods/inventory_hud_next.toml) | 1.0.0 |
| [Item Scroller](https://github.com/horizon-rust/horizon-mods/blob/main/mods/item_scroller.toml) | 0.5.1 |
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
