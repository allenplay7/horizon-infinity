# Workshop configuration index

The index covers **131 package IDs** and **136 locked version rows** from the staged registry and native layers, client extras, local add-ons and world data. The index also includes reviewed supplement pins and generated variants. A row does not imply that every package loads together.

**44** rows have a cataloged reader or settings interface, **68** are data-defined, **24** have reviewed fixed behavior, and **0** still lack a verified configuration inventory.

[Per-package JSON index](../database/workshop-config-index.json) · [Existing settings guide](settings.md) · [ATM10 comparison](atm-settings.md)

## Explicit pack seeds

| Package | Profile | Setting | Value |
| --- | --- | --- | --- |
| `betterpingdisplay` | outlands | `textFormatString` | `"%d"` |
| `blockmeter` | outlands | `toggle` | `"key.keyboard.j"` |
| `chunkmap` | base | `minimap_size` | `80` |
| `chunkmap` | outlands | `minimap_position` | `"bottom_right"` |
| `chunkmap` | outlands | `minimap_size` | `64` |
| `ench_desc` | outlands | `only_on_books` | `true` |
| `gearbox_veinminer` | base | `max_blocks` | `64` |
| `gearbox_waila` | outlands | `offset_y` | `36` |
| `inventory_hud_next` | outlands | `inv_offset_y` | `-84` |
| `inventory_hud_next` | outlands | `potions_enabled` | `false` |
| `inventory_hud_next` | outlands | `inv_mini` | `true` |
| `inventory_hud_next` | outlands | `armor_mode` | `1` |
| `ironfurnaces_foundry` | native | `misc.lightupdates` | `true` |
| `jei_horizon` | stock-client | `max_rows` | `99` |
| `jei_horizon` | stock-client | `max_columns` | `18` |
| `mekanism` | native | `heatGeneration` | `800` |
| `totemcounter` | outlands | `x` | `6` |
| `totemcounter` | outlands | `y` | `36` |

These are first-run seeds. Existing profiles keep their files. The Gearbox max-blocks seed already equals the declared port default. Other files can be seeded using their catalog defaults.

Use server settings on the host. A registered server setting can come from a world's `serverconfig/` before the profile's `config/`. Preserve client preferences, mod data and world state on upgrade. A null file can indicate a controls page, environment switch, in-game item or per-mod data location.

## Files worth preserving in Workshop

- ElevatorID and RFTools Base have dedicated registered server TOML files. Preserve the elevator ride switches and Machine Infuser settings when moving the host.
- DimStorage's tablet collection list belongs to `dimstorage-server.toml`. EnderStorage's `enderstorage.cfg` includes a startup-only slot count. Keep both mods' save data with their settings.
- Native JEI keeps `settings.txt` in its per-mod data; retain bookmarks there too. Item Scroller reads a client rules file, and Better Double Doors stores pairing in its mod data. Neither has an ATM setting to copy.

## Included client extras and locally generated data

- FPS Overlay and Smooth Swapping expose their controls in Options > Mods. Particle Rain has an editor and two profile config JSON files. The index records the locked source defaults or explicitly labeled samples. FPS Overlay starts at bottom left with the Outlands bottom-right minimap. Existing choices take priority.

- The Illager Warship and Nether Trials adapters generate world ZIPs for both full installs from pinned Java archives. The structure templates and other world data are payload, with no profile config reader or public package.

- The full Workshop install generates Materials `0.1.1-atm8.8`. Its matching Capstone keeps version `0.1.0` with a different archive hash. Only the Materials dependency changes in its manifest. Keep the original and trial versions separate.

Compiled defaults and ATM comparisons are recorded separately from editable fields. An unknown row means the file or reader was not confirmed for that version. Treat such rows, including conflicting or excluded supplement pins, as an inventory for follow-up.

Regenerate with `python tools/generate-workshop-config-index.py`. Check for stale output with `python tools/generate-workshop-config-index.py --check`.
