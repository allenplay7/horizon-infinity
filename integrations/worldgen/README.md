# Desert structure compatibility trial

This optional local datapack reconciles the pinned Regions Unexplored and YUNG's Better Desert Temples releases on Horizon `0342a42`. An additional mode accounts for the five pinned standalone world packs. Keep the original source archives and install the generated overlay at highest datapack priority in a fresh disposable world. The generator verifies the pins before reading them. It writes a separate archive for local use.

## Placement policy

Better Desert Temples empties `#minecraft:has_structure/desert_pyramid` to suppress the vanilla pyramid. Its replacement uses `#betterdeserttemples:has_structure/better_desert_temple`. Regions Unexplored adds Joshua Desert, Saguaro Desert and Outback to the vanilla tag. The overlay adds those three as optional members of the **replacement temple's** tag. It keeps the vanilla structure ID but gives it an empty biome set, so naturally generated chunks cannot start a vanilla pyramid.

The standalone Towns and Towers archive replaces the shared desert tag and uses it for its mimic pyramid. Explorify's desert shrine references the same tag indirectly. In the combined overlay, the shared tag keeps the pinned Towns and Towers values plus the optional Regions biomes, so both the mimic and shrine retain their eligible biomes while vanilla placement remains disabled. The pack also restores the Regions additions to the six other biome tags Towns and Towers replaces: pillager outposts and five village types. It preserves Towns and Towers' replacement choices for the underlying vanilla entries.

Regions Unexplored 0.5.12 supplies 71 biome definitions, but the port reports that TerraBlender region placement remains unported. The overlay fixes eligibility if those biomes are made reachable by other world generation. It does not assign biomes to the Overworld or implement Java-only feature types. Horizon recognizes the Better Desert Temples jigsaw type and its avoid-biomes placement predicate. [Regions Unexplored registry record](https://github.com/horizon-rust/horizon-mods/blob/c2c4ea5b6296a2014bf7b9417cb08d3fb9012c62/mods/regions_unexplored.toml) · [Pinned structure decoder](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-world/src/worldgen/structure/start.rs)

## Five-pack interactions

- **Nullscape** supplies the End dimension stem and End noise settings. The inspected inputs have no other owner of those paths. Its overlapping overworld base-stone and End infiniburn tags are additive. Treat combined End structure placement and existing chunk boundaries as separate runtime checks.
- **Structory** and **Structory: Towers** add separate structure definitions. Structory: Towers' pillager lookout reads the shared outpost biome tag, and it sees that tag after the merge. Its load function tag and Nullscape's load function tag are additive.
- **Explorify** has active format overlays at 129. The audit reads their effective files. Its desert shrine remains eligible through the shared desert tag.
- **Towns and Towers** supplies its own mimic and village and outpost variants. In the standalone audit, overlapping biome tags are the replacement issue; the overlay retains their pinned choices and restores Regions additions. The registry HMOD with an external jar requirement stays outside this profile.
- Nullscape, Structory and Structory: Towers each ship `data/c/worldgen/structure_icons.json`. It is outside the pinned chunk generator's worldgen registry paths. The overlay leaves icon metadata alone. Combined marker presentation remains unchecked.

The comparison used verified hashes from the [content catalog](../../database/content-catalog.json) and [world pack pins](../../pack/world-packs.json). Both overlay variants generated successfully in a temporary folder. Five offline tests cover eligibility, priority-dependent tag composition, active overlay selection and deterministic packaging. Gameplay evidence still needs fresh chunks and separate `/locate structure` checks for `betterdeserttemples:desert_temple`, `explorify:desert_shrine` and `towns_and_towers:mimic_desert`. Confirm natural vanilla pyramids are absent in the same fresh test, and check End generation and save/restart separately.

The other catalog exclusions remain independent. MIFA still needs a matching Industrial Foregoing native build. Compact Blocks and VastCompressed supply different outputs for the same crafting inputs, so keep the selected VastCompressed recipe family.

## Generate the overlay

Run from the pack root with Python 3.11 or newer. Pass local copies of the two exact `.hmod` archives named in the content catalog. Include `--world-cache .cache` only when using all five standalone world packs from that cache.

```powershell
python integrations/worldgen/build-desert-overlay.py .\desert-compat.zip --regions REGIONS.hmod --desert-temples DESERT_TEMPLES.hmod --world-cache .cache
python -m unittest discover -s integrations/worldgen -v
```

Install the new ZIP in the disposable world's `datapacks` directory and enable it last. If you manage order in the server console, use `datapack enable "file/desert-compat.zip" last` after making the archive available. Leave the source packs enabled. Load-order changes affect future generation and leave existing structures in place.

## Regions Unexplored noise trial

The Workshop host running Horizon `0342a42` skipped both Regions Unexplored noise definitions because their legacy JSON lacked `base_octave`. The [offline builder](build-regions-noise.py) accepts the pinned 0.5.12 archive and writes a separate `0.5.12+infinity.1` trial. It converts `shield` and `weighted` using the [Horizon parity calculation](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-port-pack/src/upgrade/noise.rs). The amplitude terms preserve the old normalization. All other resources stay intact.

Run from the repository root with a new output path outside the managed profile.

```powershell
python integrations/worldgen/build-regions-noise.py .cache/regions_unexplored.hmod regions-trial.hmod
cargo horizon-mod check regions-trial.hmod
```

The [dedicated server check](test_regions_noise.py) covered three starts with all 13 Workshop datapacks enabled. The stock archive logged the rejection once. The trial loaded without it. Restoring stock brought the warning back. The same saved drive held 77 chests on both reloads. The host and both guest folders were staged together. No guest joined during the noise trial.

We also ran [two Workshop guests](../../tests/test_workshop_cpu_pickup.py) with the same noise trial on the host and both clients. All six guest connections across three server starts reached WAILA. No trial log reported the missing `base_octave`. Restoring stock brought back the warning.

This change supplies no TerraBlender routing. Natural placement of the 71 biome definitions remains unverified. The pack still installs the stock archive. Keep world generation experiments on test saves.
