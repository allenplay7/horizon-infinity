# Workshop mining trial

[Workshop setup](setup.md#install-workshop-with-outlands) · [Mining results](../integrations/autopickup/README.md#two-miners-in-the-same-area) · [Crafting CPU results](../integrations/terminal/README.md#checking-for-hoppers-before-mining)

**For testers who already have the three reviewed local builds.** This option changes the existing Workshop client and its paired server together. Standard Workshop and the registry pack stay unchanged. The repository supplies patches and checks. It does not distribute these three compiled builds.

| Local file | Trial version | What changed |
| --- | --- | --- |
| `ae2_horizon.hmod` | `0.8.7-preview.12.1+infinity.11` | Checks the miner's tool, inventory and nearby collectors before dropping a loaded CPU. Includes job-specific controls. |
| `gearbox_veinminer.hmod` | `0.1.3+infinity.2` | Keeps secondary jobs at their original positions and respects the block drops rule for XP. |
| `autopickup.hmod` | `1.4.21+infinity.4` | Tracks each miner’s drops and keeps nearby mining from claiming a guest’s furnace XP in the tested cases. |

**Already using AutoPickup `+infinity.2`?** Run `python tools/install.py --check-workshop` to confirm the installed versions. [Restore the original pair](#restore-the-previous-versions) before installing `.4`. Existing `.2` pairs still pass verification and ordinary repair preserves them. The installer rejects mixed versions and new `.2` installs. For a separate `.2` metadata check, use `--legacy-mining-trial` in place of `--mining-trial` with `workshop-update-lock.py`.

The [two-guest trials](../integrations/autopickup/README.md#results-with-and-without-clumps) covered furnace output with and without Clumps, a player standing on a slab, a thrown bottle’s existing XP orb, wheat, disabled block drops and loaded CPUs. The [single-player furnace check](../integrations/autopickup/README.md#single-player-furnace-output) also paid once. A local host mining alongside a guest, simultaneous bottle impact and mining, large farms and independent powered networks still need testing. Finish crafting orders before moving machines. A loose unit can despawn or reach a collector after the check.

## Switch a stopped test profile

1. Finish orders and collect loose items. Stop the client and server on every computer. Back up the test saves. If Horizon shows a version-change warning on reopening, compare the listed changes to the expected trial versions. Choose **Back Up and Open** only when they match.
2. From the pack source folder, run the [standard repair](workshop-terminal.md#update-workshop) first. The trial accepts current Workshop with standard AE2 `+infinity.4` or job controls `+infinity.7`. Apply native options separately.
3. Set `$mods` to the folder with the three [exact archives](../pack/workshop-mining.json). Use this order on each computer.

```powershell
$mods = 'C:\HorizonTrials\mining'
python tools/repair-workshop.py --trust-native-code --mining-trial `
  "$mods/ae2_horizon.hmod" "$mods/gearbox_veinminer.hmod" "$mods/autopickup.hmod"
python tools/install.py --check-workshop
```

Confirm all three trial versions and three verified rollback archives before joining. Keep `Workshop/.mining-originals` with this profile. It holds one copy of each original package for offline restoration. Running ordinary repair preserves the trial. For a separate metadata check, run `python tools/workshop-update-lock.py PATH_TO_PROFILE --mining-trial` with any installed native options (`--safe-quarry`, `--atm-seeds`, `--mek-upgrades`).

## Restore the previous versions

Stop every guest and host again. Run both commands on each machine.

```powershell
python tools/repair-workshop.py --trust-native-code --restore-mining
python tools/install.py --check-workshop
```

This restores the three original versions, including your previous AE2 choice. It leaves the world at its latest save. Restore before using `--job-controls` or `--restore-controls`. If a file check fails, keep the profile closed and preserve both the backup folder and any interrupted repair folder.

## Reproduce the source inputs

Developers need the [original AE2 registry archive](https://github.com/horizon-rust/horizon-mods/releases/tag/ae2_horizon-0.8.7-preview.12.1) and local Git repositories containing [Vein Miner 8a5a959](https://github.com/GearBox-MC/veinminer/tree/8a5a9592666e6d3aa1e27ffd6d3849d226581c5c) and [AutoPickup 9d61cc9](https://github.com/Lukarbonite/AutoPickup/tree/9d61cc9145d2ec675a8d52500f702b72b4e0aec1). Point the second repository path at the AutoPickup repository root. Choose new output folders under an existing directory.

```powershell
$ae2 = '.cache/ae2_horizon-0.8.7-preview.12.1.hmod'
python tools/prepare-workshop-mining.py --ae2 $ae2 --sources C:\src\veinminer C:\src\AutoPickup --out C:\HorizonTrials\source
```

The tool reads the pinned Git revisions, applies the patches, restores the measured line endings and checks every source tree. It leaves both checkouts alone. Keep the licenses and notices with the sources. See the [AE2](../integrations/terminal/README.md#loaded-cpu-trial), [Vein Miner](../integrations/veinminer/README.md#reproduce-the-build) and [AutoPickup](../integrations/autopickup/README.md#build-from-source) build notes. The staged trees already contain all trial patches. Build with Rust 1.99.1 and Horizon SDK `0342a42` from each staged folder using `cargo horizon-mod build --wasm`.

**Matching source does not guarantee an identical binary.** An independent Windows build of AutoPickup had matching source inputs and SDK usage, but the Rust dependency identifiers and compiled WebAssembly differed. The switch accepts only the tested hashes. Keep other builds isolated for separate validation.

To check local build outputs and prepare the exact three files for the switch, run this from the pack source folder. The tool can repack the reviewed raw AE2 output with the original archive's compressed resources.

```powershell
$src = 'C:\HorizonTrials\source'
python tools/prepare-workshop-mining.py --ae2 $ae2 --archives `
  "$src/ae2_horizon/target/horizon-mod/ae2_horizon.hmod" `
  "$src/gearbox_veinminer/target/horizon-mod/gearbox_veinminer.hmod" `
  "$src/autopickup/target/horizon-mod/autopickup.hmod" --out C:\HorizonTrials\mining
```

The original `.2` [switch rehearsal](../tests/test_workshop_mining_sources.py) used real archives, a stopped disposable profile and simulated launcher selection. Starting from either AE2 version, only six installed packages and the installation record changed. After restoration, all 209 tracked files matched the originals. The [.4 migration checks](../tests/test_repair_workshop.py) cover refusal to overwrite a legacy trial and switching after restoration. An offline rehearsal with both sets of original AE2 files verified all six restored archive hashes after switching from `.2` to `.4` through the original versions. Gameplay trials used a separate loopback profile with two Survival guests and an additional terrain fix.
