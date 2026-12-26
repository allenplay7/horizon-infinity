# Native preview setup on Windows

The native preview uses Horizon game `26.4.1` and launcher base `nightly-2026-12-25-0342a42`. Prepare that exact Nightly in Horizon Launcher using your own Minecraft installation. The preview is a separate profile with Iron Furnaces Foundry, Lootr, Mekanism, the locked WebAssembly mods, and six original content add-ons.

**Availability.** The tested Mekanism build is access-restricted. The standard preview works without it. For the native profile, obtain all three exact archives via authorized access and put them in a local folder named native-archives before staging. Review [names and SHA-256 pins](../pack/native.lock.json).

## Stage and review the source

From the project root, with Python 3.11 or later:

```powershell
python tools/install-native.py .\native-client-review --stage-only --native-archives ./native-archives
```

Stage mode verifies the three native archive hashes and SDK pins, extracts the source into `native-source`, retains the verified archives in `native-archives`, and stages 15 WebAssembly packages and six content packages in `horizon-mods`. The staging step operates independently of the launcher. The `stage.json` record lists artifact names and hashes. Local copies of the published artifacts can be supplied with `--native-archives <directory>` and `--wasm-archives <directory>`. Without local files the installer tries the pinned release URLs. The restricted download returns 404 without access.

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
python tools/install-native.py .\native-server-review --stage-only --native-archives ./native-archives --side server
```

The server stage contains the three verified native source projects, seven server-compatible WebAssembly packages, six content packages, common configs, and mod flags. It is a staging folder. Dedicated hosting also requires a separately exported native server engine and the host's server settings. The stage itself requires neither the launcher nor a running game or server.
