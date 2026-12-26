# Horizon Infinity

An unofficial technology pack for Horizon 26.4.1. [Compatibility dashboard](https://allenplay7.github.io/horizon-infinity/) · [Expedition log](https://allenplay7.github.io/horizon-infinity/quests.html) · [Experimental downloads](https://github.com/allenplay7/horizon-infinity/releases)

## Play the preview

Use **Horizon Infinity Experimental 1** in the launcher if already installed. Start a new survival world. Try the map, the recipe viewer and vein mining, then connect a fuelled AE2 vibration chamber to an ME controller and drive. Insert a storage cell. The [field log](docs/quests.html) tracks seven optional challenges in your browser. It does not inspect saves.

For another Windows machine, first install and prepare Horizon nightly 2026-12-25 (0342a42) using your own game installation. Download the release source, extract it, and run `python tools/install.py` from the project root with Python 3.11+ and curl. The installer rebuilds the experimental archive, reads its manifest, verifies registry downloads and creates a fresh launcher instance. It refuses an existing instance of the same name. Select the new instance yourself. The archive is ready for registry review. The launcher's Java pack importer cannot install a local .hpack.

The archive has 15 exact registry references. No Java jars, third-party mod binaries, ATM10 overrides, quests or rewards are distributed. The standalone installer writes seven observed configuration files on first use. Its two adjustments cap vein mining at 32 blocks and set the map to 80 pixels. Horizon restricts archive overrides, so the standalone settings step is separate. Use `python tools/generate-configs.py PATH_TO_PROFILE` to seed missing files only. Unknown settings use mod defaults.

## Host a server

Run `python tools/stage-server.py NEW_DIRECTORY` to check and stage the seven shared mods. Initialize Horizon's server in that directory using the same nightly and your own EULA decision. Keep online authentication on for public play. Our two-client test used a local-only, offline whitelist. Clients need the full pack. Avoid upgrading an existing world. For rollback, keep the old profile and a closed-world backup together and reopen them on their original version. No cross-version migration is certified.

## Optional Infinity Core

The separate [content mod](mods/infinity-core) adds the Resonance Relay and Infinity Core. Use a new test profile with the exact preview mods. Put the .hmod in horizon-mods and enable infinity_core on both sides. Removing it from a world that uses its items is unsafe. It is a prototype outside the registry. Horizon loaded the two items and recipes in a disposable client world. End-to-end crafting remains unverified.

## Rebuild and check

```sh
python tools/discover-ports.py
python tools/watch.py
python tools/check-updates.py
python tools/build-pack.py
python tools/core.py
python -m unittest discover -s tests -v
python tools/generate-dashboard.py
```

The first two commands refresh metadata. Skip them for the committed snapshot. Use `python tools/smoke.py PATH_TO_NIGHTLY_DIRECTORY` on Windows after building. It creates a disposable profile, generates a survival world, reopens it and leaves logs in the printed directory. No real saves are used.

The [official release](https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/10433859) supplies the file IDs. CFWidget supplies file discovery and project titles. The [Horizon CSV](https://github.com/horizon-rust/horizon/blob/HEAD/docs/modpacks/atm10-mods.csv) provides historical Java ID hints. Registry entries come from the [live index](https://horizon-rust.github.io/horizon-mods/index.json). Exact normalized names and curated alternatives are leads. Missing means no match in this scan. A project can map to several ports and one port may cover more than one project.

At 05:24 UTC daily, GitHub Actions refreshes data, queries GitHub and GitLab, checks published releases for selected sources, rebuilds existing pins, tries each changed pin in isolation and proposes changes. Search results are unreviewed and bounded to one page per host. Inspect candidate licensing and SDK support before adding any new pin. The Windows workflow requires a trusted Flowberry runner and manual dispatch from main. No automatic stable promotion.

## Evidence and limits

[Windows world tests](tests/windows.json) · [Dedicated restart](tests/network.json) · [Rejected recipes](database/rejected-cables.json) · [Next milestones](ROADMAP.md)

The scanner compares resource IDs, exact recipe signatures, declared dependencies, linked Wasm hashes and known duplicate providers. It cannot infer every runtime registration, tag overlap, GUI binding, exploit or energy mismatch. AE2 has partial evidence. No mod has full parity certification. Console fixtures verified a powered network, hopper smelting and restart persistence. Survival acquisition, mining power interoperability, automated ME transfers, remote multiplayer, migrations and endurance remain open. The miner logged four duplicate runtime GUI sprite warnings.

Independent community project. Third-party names and metadata belong to their owners.

