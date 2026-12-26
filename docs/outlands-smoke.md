# Outlands startup and reopen

[Install](setup.md) · [Choose a viewer](outlands-viewer.md) · [Per-mod gameplay checks](outlands-checks.md) · [Results](../tests/outlands-viewer-smoke.json)

## Current ten-ZIP installer

We repeated both tests with [Compact Blocks](compression.md), [Expedition](outlands.md#expedition-quests) and the three client extras. Both setups passed the archive, HUD, map join and save checks. **Stock JEI stopped when the world reopened.** The game still loaded. Native JEI passed both launches. [Current test record](../tests/outlands-compression.json)

| Recipe viewer | First launch | Reopen |
| --- | --- | --- |
| Stock JEI | Passed | Failed the 100 ms hook limit |
| Native JEI | Passed | Passed |

The same failure occurred in the earlier setup below. These runs do not establish how often it happens. [Switch viewer or recover](outlands-viewer.md)

## Earlier nine-ZIP installer

**Stock JEI can disappear on reopen.** The native viewer passed this comparison. It requires a trusted Windows build. For stock users, try restarting the game or using the built-in recipe book.

| Full install | New world | Same save after restart |
| --- | --- | --- |
| Stock JEI 0.5.0, 31 WASM modules | Passed | JEI exceeded the 100 ms limit. The game still saved and reported success. |
| Native JEI 0.10.12+foundry.17, 30 WASM modules | Passed | Passed |

Both used all nine ZIPs, the registration companion, all three client extras and seed `4242`. Each launch reported 117 chunks, rendered at least 1,800 frames, joined Chunk Map and saved. All file checks passed. The same [world generation limits](world-checks.md#files-horizon-skips) and 28 Silent’s Gems source warnings appeared throughout. The compatibility ZIP supplies the ore definitions. See [mining results](outlands-mining.md).

The comparison used real Windows clients with simulated launcher instance selection and an existing verified native build. It checks startup and persistence. [Earlier gameplay tests](outlands-viewer.md#what-passed) checked recipe search, transfer, crafting and multiplayer.

## Repeat on Windows

From the repository root, replace the placeholders with your prepared version directory and a new results folder. Use the original nightly for the first argument in both commands. Run one at a time.

```powershell
python tools/smoke-outlands.py "PATH_TO_VERSIONS/nightly-2026-12-25-0342a42" stock-results --work-dir .
```

Only use this second command if you trust the installed native build. Native code runs with your account permissions. Replace `NATIVE_BUILD_TAG` with the folder name printed by the native installer, beginning with `native-0342a42-`. The test checks the build receipt and library hashes before launch.

```powershell
python tools/smoke-outlands.py "PATH_TO_VERSIONS/nightly-2026-12-25-0342a42" native-results --work-dir . --native-jei NATIVE_BUILD_TAG --trust-native-code
```

The tool uses one temporary profile per command, shares cached packages where possible and removes the profile afterwards. It leaves `results.json`, `fresh.log` and, if the world saved, `reopen.log`. Review logs for personal information before sharing. The current test also compares the [fresh HUD defaults](outlands-hud.md) before launch and after both stages. A hook trap fails the test even if the client exits normally. Known file notices are reported separately. The two results directories must be new.

## Timing experiment

A local WASM experiment delayed background recipe loading by 80 ticks. Reading 5,501 crafting recipes took 94 ms. Searching and transferring one oak log produced four planks. Loading smaller categories first gave readings of 87, 81, 78 and 103 ms, and the Voidium Pickaxe recipe opened. These are elapsed times. Horizon also measures thread CPU time. All four runs finished, but this sample cannot establish a reliable fix. The installer keeps the published WASM archive unchanged.
