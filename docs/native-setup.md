# Native preview setup on Windows

The native preview uses Horizon game `26.4.1` and launcher base `nightly-2026-12-25-0342a42`. Prepare that exact Nightly in Horizon Launcher using your own Minecraft installation. The preview is a separate profile with Iron Furnaces Foundry, Lootr, Mekanism, the locked WebAssembly mods, and six original content add-ons.

The pack provides the pinned Mekanism source archive as a release asset. Foundry and Lootr come from their own release pages. The lockfile records the exact versions, download URLs and SHA-256 hashes. Individual mod fixes belong in the respective upstream port repositories. [Mekanism source archive](https://github.com/allenplay7/horizon-infinity/releases/tag/native-input-0342a42) · [Native lockfile](../pack/native.lock.json) · [Upstream projects](port-choices.md#upstream-projects)

## Stage and review the source

Run from the project root with Python 3.11 or later and curl on your PATH.

```powershell
python tools/install-native.py .\native-client-review --stage-only
```

Stage mode downloads the pinned artifacts, verifies the three native archive hashes and SDK pins, extracts the source into `native-source`, retains the verified archives in `native-archives`, and stages 15 WebAssembly packages and six content packages in `horizon-mods`. The staging step operates independently of the launcher. The `stage.json` record lists artifact names and hashes. To stage local copies, pass `--native-archives <directory>` and `--wasm-archives <directory>`.

Review the source and the [static preflight](../integrations/native/README.md) before trusting the build. Native Rust and its Cargo build scripts or dependencies can execute with your Windows account's privileges. The trust decision is yours. Horizon Launcher remembers native permission for the installation and provides a revocation control in Settings → Storage.

## Install the reviewed client stage

Run this after reviewing the exact staged sources and deciding to trust them:

```powershell
python tools/install-native.py .\native-client-review --trust-native-code
```

Use `--launcher <path-to-horizon-launcher.exe>` for a custom executable location. If your data lives in a nonstandard location and automatic receipt discovery needs an override, pass `--launcher-data <folder-containing-versions>`. That argument locates the receipt and the pinned base for verification.

The installer creates a fresh **Horizon Infinity Native Preview** instance and restores the previously selected instance. Use `--instance-name <name>` to choose a different fresh name if the default already exists. The build command is `horizon-launcher native-build <verified-source-folder> --instance <new-id> --version nightly-2026-12-25-0342a42 --trust-native-code`. The installer checks the new instance's selected build, `native-mods.json` SDK pins, the reviewed source hashes, and the generated DLL hashes. Select the new instance in the launcher when you are ready to play. If a build fails, the new profile and reviewed stage are available for inspection. Choose a new name for a separate retry.

## Stage dedicated-server files

```powershell
python tools/install-native.py .\native-server-review --stage-only --side server
```

The server stage contains the three verified native source projects, seven server-compatible WebAssembly packages, six content packages, common configs, and mod flags. It is a staging folder. Dedicated hosting also requires a separately exported native server engine and the host's server settings. The stage itself requires neither the launcher nor a running game or server.
