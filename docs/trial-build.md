# Build the native trial profile

Use Horizon Nightly `nightly-2026-12-25-0342a42`, Minecraft 26.4.1 and one isolated Windows launcher installation. Prepare that Nightly once with your own Minecraft installation. Reuse its game files, toolchain, downloads and a disposable trial instance. The **10 native projects** are Foundry, Lootr and Mekanism from the native preview, plus seven candidates from the trial lock. [Windows setup](setup.md) · [Native preview setup](native-setup.md) · [Trial candidates and checks](next-trials.md)

## Stage the full trial once

Use Python 3.11 or later and curl from the project root. This command downloads and checks the pinned packages without compiling or launching native code. Use a local drive that supports hard links. The ten native projects share one source directory. The profiles share 20 identical archives. Leave those files intact and keep saves and settings separate.

```powershell
python tools/stage-trial.py .\trial
$source = Resolve-Path .\trial\native-source
```

The `trial/client` folder is a multiplayer guest with 28 runtime packages. The `trial/server` folder has 21. Both need the ten native projects built below. Use the staged folders as disposable game directories or move their settings and packages into empty test profiles on the same volume. Never overwrite an existing world. The hosted checks stage the files only.

This setup includes [three field experiments](trial-results.md#field-trial), two published for 26.3. Read the limitations before testing. To omit those three, use the manual setup below instead.

## Manual setup without field experiments

From the pack root, set `$trialStage` to your existing native client stage. If you need one, create it once. The optional archive arguments reuse downloads that you already have.

```powershell
$trialStage = ".\native-trial"
if (-not (Test-Path -LiteralPath $trialStage)) {
    python tools/install-native.py $trialStage --stage-only
}
$source = Join-Path $trialStage "native-source"
python tools/trial-sources.py $source
```

For an offline base stage, pass `--native-archives <directory> --wasm-archives <directory>` to the installer. The usual `INFINITY_CACHE` setting shares the base WASM cache. Pass `--archives <directory>` to `trial-sources.py` to reuse available candidate archives. The candidate tool verifies hashes and manifests and refuses an existing candidate directory. Add the seven projects once to the same source tree as the three base projects. Review all ten projects and their Cargo build inputs before trusting them.

Reuse an installed disposable client preview instance and a separate disposable server profile, or copy the matching staged base packages, flags and configs into each profile once. To include the Experimental 2 extras, run this once against the unexpanded base profiles:

```powershell
python tools/expand.py .\trial-extras --client CLIENT_BASE --server SERVER_BASE --extras-only --share
```

Copy the matching overlay archives from `trial-extras/client/horizon-mods` and `trial-extras/server/horizon-mods` into the respective trial profile's `horizon-mods`. Enable the intended IDs in `horizon-mods.txt` using `mod.<id>:true`. The [expansion lock](../pack/expansion.lock.json) also provides the exact URLs and hashes for manual staging. Keep shared packages aligned for both guests and the server. AutoPickup can stay server-side for a dedicated trial.

## Build the client and export the server

Use the executable and environment for your isolated launcher. Find the disposable instance ID with `instance list --json`. Explicit trust authorizes compilation and execution of native code with your account privileges, and the launcher remembers this setting.

```powershell
$launcher = "C:\path\to\horizon-launcher.exe"
$nightly = "nightly-2026-12-25-0342a42"
& $launcher instance list --json
& $launcher native-build $source --instance TRIAL_INSTANCE_ID --version $nightly --trust-native-code
& $launcher native-build $source --server-output .\trial-engine --version $nightly --trust-native-code
```

The server export uses a fresh output directory and the same reviewed sources. If an enabled server WASM package declares native internals, place its verified `.hmod` directly in `$source` before exporting so the launcher can read that declaration. Use the same OS and architecture as the server. Set the disposable server's `server.toml` `engine.path` to the absolute engine path printed by the export. Review the server settings and make the EULA decision yourself. [Pinned dedicated-server guide](https://github.com/horizon-rust/horizon/blob/0342a42/docs/hosting.md)

## Verify the builds

Set `$clientBuild` to the selected native version directory. Run this check against the same source tree you reviewed. It compares the two compilation receipts to that tree and verifies the DLLs in place. Archive verification takes place during staging.

```powershell
python tools/check-trial.py $source $clientBuild --server .\trial-engine
```

## Read the results

Check both `native-mods.json` receipts against the [base pins](../pack/native.lock.json) and [candidate pins](../pack/next-trials.json). The receipts should show the exact Horizon commit, all ten IDs at the expected versions, and an empty `left_out` list. A successful compile covers build compatibility. See the [two-player trial results](trial-results.md) for the checks that passed and the remaining gaps. Use fresh trial worlds and follow the [feature checks](next-trials.md), including a save, restart and reconnect for each feature group.

The optional `--share` flag stores identical client and server archives once inside the new trial stage. Both sides refer to the same bytes. Replace a package as a whole when updating. Never edit a linked archive in place. The source profiles stay independent.
