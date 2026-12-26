# Stage the verified Harvest world fixes

This tool prepares two local datapack ZIPs for a new Harvest world on Minecraft 26.4.1, Horizon Nightly `0342a42`. The output hashes must match the [verified combined restart](../tests/combined-trial.json). The generated data stays local.

- `infinity_powah_loot-0.1.0.zip` supplies the six repaired uraninite loot tables. Normal and Silk Touch results passed on the trial server. [Powah loot evidence](../tests/powah-loot.json)
- `zzz_infinity_features.zip` supplies the full worldgen overlay tested in Harvest. It includes the Silent’s Gems feature entries, repaired structure pools and Regions Unexplored noise conversions. The original mod files can still emit load warnings. [Feature overlay details](../integrations/features/README.md)

## Preview and stage

1. Stop the server. Install the Harvest packages, then stage the five [standalone world packs](../pack/world-packs.json) into the new world’s `datapacks` directory. Leave any unrelated staged ZIPs in place.
2. From the repository root, preview the two additions.

   ```powershell
   python -B tools/install-world-fixes.py --server PATH_TO_SERVER --world NewHarvest --source PATH_TO_NATIVE_SOURCE
   ```

   `--source` points to the Harvest native source root containing the `powah` project. If you have the pinned Powah source archive, use `--powah PATH_TO_POWAH_HMOD` instead. A verified `powah.hmod` in the shared cache also works.

3. Repeat the command with `--apply` before starting the world. The two ZIPs go in the **server world’s datapacks directory**. Keep the feature overlay at highest priority. The separate [world registry companion](world-registrations.md) belongs in the mod directories on both sides.

Use `--cache PATH` to share verified input downloads and generated ZIPs. Identical staged files are reused. New files are hardlinked from the local cache when possible. An existing file with different bytes stops the run before any new file is staged. If the first startup has already written terrain, keep that world and roll out new fixes in a separate one.

## Python entry point

```python
import runpy
from pathlib import Path

install = runpy.run_path("tools/install-world-fixes.py")["install"]
server = Path("PATH_TO_SERVER")
result = install(
    server,
    Path("PATH_TO_NATIVE_SOURCE"),
    server / "NewHarvest" / "datapacks",
    apply=False,
)
```

Set `apply=True` after reviewing the report. The function only needs the staged world ZIPs and server package files. It can run before the world has a `level.dat`. [Harvest trial results](harvest-results.md)
