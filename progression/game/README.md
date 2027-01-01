# Building the in-game Atlas

The Atlas runs inside `infinity_local_world_registrations` 0.1.15 for Max 119.8.38, 0.1.14 for Max 119.8.37, 0.1.13 for Max 119.8.33 through 119.8.36, 0.1.12 for Max 119.8.31 and 119.8.32, 0.1.11 for Max 119.8.30, 0.1.10 for Max 119.8.29 and 0.1.9 for Max 119.8.26 and 119.8.27. The interactive crafting grids and expanded field notes are specific to the browser companion. Its Rust UI lives under `progression/game/src`. The browser and game both use the progression catalog in `progression/`. Make milestone and guide changes there, then regenerate the browser page and stage the game build.

For the exact wording packaged in .37, use [the tested source](https://github.com/allenplay7/horizon-infinity/tree/7103ac6b9795ecf3d55d5700026573940a29d81d). The shared catalog now clarifies the summoner and calling book steps for the browser and the next game build.

Use Python 3.11 or newer and the local Max 119.8.25 archives. The preview cache labels the pack `042.hpack` and World Registrations `049.hmod`. Staging verifies the pack's SHA-256, then verifies the World Registrations archive against the pin inside that pack. The step layers the Rust sources and generated quest table over the original registration payload in a new local working directory. Keep that directory outside the checkout.

From the pack root, with the preview cache beside it, run the following commands.

```powershell
python -B tools/stage_atlas.py ../Max119-Preview/119.8.25/files/042.hpack ../Max119-Preview/119.8.25/files/049.hmod ../atlas-build
Set-Location ../atlas-build
cargo-horizon-mod horizon-mod build --wasm
```

The default stage command produces the 0.1.9 source used by Max 119.8.26 and 119.8.27. For the 119.8.29 trial, add `--drawers ../Max119-Preview/119.8.25/files/038.hmod` to the stage command and choose a new build directory. This stages World Registrations 0.1.10 and its built-in client resource pack. The stage command checks the Functional Storage archive against the Max pin before generating the 39 drawer item models.

For the Max 119.8.38 trial, supply the .25 pack, baseline and the same .25 drawer, Mekanism and AE2 inputs as for .33. Use both `--trail --ritual`. This stages 0.1.15. The .37 staging source remains available at commit 7103ac6. Open **J → 6 → Arcane network** and page past Objective to check the summoning layout. The Janitor and Crusher maps use the same north-up grid as the browser. The second diagram labels iron, gold, copper and silver with Fe, Au, Cu and Ag. Turn the page again for the crushing steps. All 36 automatic milestones and the 11 field challenges keep their previous IDs. The Foliot delivery is a field challenge.

To reproduce the two pack steps, use `python tools/max_registry_trial.py <verified-.35.hpack> --occultism-art` and then `python tools/max_registry_trial.py <verified-.36.hpack> --atlas-ritual`. The first step requires the newer Occultism native build. The second reuses that exact native set. The .37 pack contains the lock and overrides. The player needs the corresponding mod files in the private catalog.

For the Max 119.8.33 trial, add `--trail` to the .31 stage command with its pinned drawer, Mekanism and AE2 inputs. This stages World Registrations 0.1.13 and the upgraded Treasure trail in the J Atlas. Omitting `--trail` still stages 0.1.12 with the .31 inputs. Max 119.8.34 retains the exact .33 Atlas archive. To verify the pack change, use `python tools/max_registry_trial.py <path-to-verified-.33.hpack> --ae2-fuel` and compare the resulting hash with [the reviewed lock](../../registry/max-ae2-fuel-trial.json).

For Max 119.8.32, reuse the .31 World Registrations archive. Only AE2 and the seven data packages that pin its dependency chain change. Pass the .31 pack and `--atlas-terminal` to `tools/max_registry_trial.py`. Use `--target atlas-terminal` with catalog, import and status checks.

For Max 119.8.31, keep the .30 staging arguments below and add `--ae2 ../Max119-Preview/119.8.30/files/002.hmod`. The server data layer adds 90 AE2 block drops. Use `--atlas-storage` with the .30 pack in `tools/max_registry_trial.py` and `--target atlas-storage` with catalog, import and status checks.

For Max 119.8.30, pass both `--drawers ../Max119-Preview/119.8.25/files/038.hmod` and `--mekanism ../Max119-Preview/119.8.29/files/072.hmod`. The new stage adds 12 corrected Mekanism loot tables to the existing server data pack. Their explosion conditions use the current Horizon predicate format. The original .29 client resources are unchanged. Run `tools/max_registry_trial.py` with the .29 pack and `--atlas-drops` to reproduce the new manifest. Use `--target atlas-drops` with the private catalog, import and status checks.

The build uses Horizon Nightly SDK `a397caeaceaf33013856fcc42e439022effa5edb`, with the matching Rust `1.99.1` toolchain used for the candidate. Use the matching Horizon CLI and SDK cache. The build writes `target/horizon-mod/infinity_local_world_registrations.hmod`. The build command generates the WASM and its manifest metadata. The stage command produces only the source build tree.

Verify the inputs and generated content from the pack root.

```powershell
python -B tools/check_atlas_advancements.py ../Max119-Preview/119.8.25/files/042.hpack
python -B tools/build_atlas.py --check
python -B tools/build_atlas_game.py ../atlas-build/src/quests.rs --check
python -B -m unittest discover -s tests -p test_stage_atlas.py
```

For the 0.1.13 quest table check, pass `--trail` to `tools/build_atlas_game.py`.

Rebuilds can reuse the local SDK and Cargo caches. The parent archive supplies all local `data/` and `assets/` entries and the original JAR references. Keep those inputs in the local build directory with their included notices.
