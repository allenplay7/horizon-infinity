# Local feature compatibility overlay

Run from the pack checkout against the original local downloads. Use `python integrations/features/build-feature-overlay.py feature.zip --silentgems PATH --repurposed PATH` for E3. Add `--regions PATH` for Harvest. The script verifies the pinned sizes and SHA-256 hashes, then creates a new ZIP for local use.

Enable the matching ZIP at highest priority in a disposable world's datapacks directory. Use one feature overlay per world. The ZIP has root pack metadata and data folders for the world registries that Horizon 0342a42 loads. Content compilation may still warn about the original HMODs.

- Silent Gems adds the 28 missing configured ores under the current feature registry path. The original placed features and biome modifiers retain their IDs.
- Repurposed Structures repairs 60 mineshaft pools, including 15 starts. Adjacent copies split large weights into legal values while retaining the vanilla jigsaw pool's weighted element sequence.
- Harvest also converts two legacy Regions Unexplored noise definitions using the pinned converter's parity normalization. The archive does not directly reference either noise by ID. TerraBlender biome placement and the separate Nullscape End tag errors require independent verification.

Three tests pass and both profiles generated from the pinned archives. Validate placement in new chunks before applying this to an existing world.

Durable fixes belong in the upstream ports. [Silent Gems](https://github.com/AdLf0208/silentgems), [Repurposed Structures](https://github.com/AdLf0208/repurposed_structures).
