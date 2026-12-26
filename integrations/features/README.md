# Local feature compatibility overlay

Run from the pack checkout against the original local downloads. Use `python integrations/features/build-feature-overlay.py feature.zip --silentgems PATH --repurposed PATH` for E3. Add `--regions PATH` for Harvest. The script verifies the pinned sizes and SHA-256 hashes, then creates a new ZIP for local use.

Add `--all-pools` to scan the pinned Frontier data archives in the shared `.cache` folder. With `--regions`, it also scans the feasible Harvest content pins, Regions Unexplored and the five standalone world packs. Use `--cache PATH` to point to another cache. The scan reports absent archives, aborts on failed verification or ambiguous repaired pool paths, and writes only pools with oversized weights. The current cache scan also repairs the Better Desert Temples hallway doorway and Better Jungle Temples statue pools.

Enable the matching ZIP at highest priority in a disposable world's datapacks directory. Use one feature overlay per world. The ZIP has root pack metadata and data folders for the world registries that Horizon 0342a42 loads. Content compilation may still warn about the original HMODs.

- Silent Gems adds the 28 missing configured ores under the current feature registry path. The original placed features and biome modifiers retain their IDs.
- Repurposed Structures repairs 60 mineshaft pools, including 15 starts. Adjacent copies split large weights into legal values while retaining the vanilla jigsaw pool's weighted element sequence.
- Harvest also converts two legacy Regions Unexplored noise definitions using the pinned converter's parity normalization. The archive does not directly reference either noise by ID. TerraBlender biome placement and the separate Nullscape End tag errors require independent verification.

Validate placement in new chunks before applying this to an existing world.

Durable fixes belong in the upstream ports. [Silent Gems](https://github.com/AdLf0208/silentgems), [Repurposed Structures](https://github.com/AdLf0208/repurposed_structures).
