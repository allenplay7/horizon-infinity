# Max progression modules

This private build adds three data-only mods to the 56-mod [Max launcher edition](../editions.md). The resulting `horizon_infinity_max` version `0.1.0-rc.2` has 59 exact pins and retains all six display settings. The build leaves the published 56-mod archive and the separate 119-mod installation unchanged.

| Module | Version | Contents | Required modules |
| --- | --- | --- | --- |
| `infinity_core` | 0.1.1 | Resonance Relay and Infinity Core, including recipes, models and two sprites | `ae2_horizon =0.8.7-preview.12.1`, `infinity_nexus_core ^1` |
| `infinity_expedition` | 0.1.0 | 13 Survival milestones from the camp kit to an ME network | `ae2_horizon =0.8.7-preview.12.1` |
| `infinity_expedition_core` | 0.1.1 | Two more milestones for collecting the relay and the core | `infinity_expedition =0.1.0`, `infinity_core =0.1.1` |

All three modules target Horizon API 0.2 and Minecraft 26.4.1 on both client and server. Max pins Infinity Nexus Core to 1.0.2. The 15 milestones preserve their existing advancement IDs and award a total of 261 XP.

## Source

- [Item definitions and recipes](../../mods/infinity-core) and the [sprite generator](../../integrations/textures/build-infinity-items.py) supply the two items.
- [Expedition chapters](../../progression/chapters.json) and the [advancement builder](../../tools/quests.py) supply the milestones.
- The [Max builder](../../tools/max_registry_content.py) combines these sources, updates the Core dependency for the two extra milestones and writes the new pack. It embeds no third-party mod archives in the pack.

See the [project license](../../LICENSE) for the MIT grant covering original Infinity module code, data and sprites owned by the project. Third-party material retains its own terms. Draft records still use a pending license identifier by default; use `--approved-mit` only after reviewing the particular payload and confirming its material is covered by the grant. Include all applicable notices with any distribution.

## Build and check a private copy

Use Python 3.11 or later from the repository root. Save a copy of the [public Horizon index](https://horizon-rust.github.io/horizon-mods/index.json) as `index.json` and choose a new output directory.

```powershell
python -B tools/max_registry_content.py ../Max-review --index index.json --drafts
python -B tools/max_registry_content.py ../Max-review --check
python -B -m unittest discover -s tests -p "test_max_registry_content.py"
```

The first command creates four archives in `files/`, a checksum list, a private `index.json` and optional project drafts under `registry/`. It refuses an existing output folder. The private index uses absolute local file URLs for the four archives. Keep the folder in place and use it only in an isolated launcher test profile. The commands do not install anything or change existing worlds.

The second command rebuilds the four archives in memory and checks the saved copies and private records. It compares each module’s declared dependencies with the index, including the exact version requirements and empty dependency hash fields. The pack pins the actual SHA-256 of every mod. Only the three modules above may have dependency records. The other 56 pins still pass through the [standard registry checks](../../tools/build-registry.py).

## Check published module records

Once all three modules appear in the public index, save a fresh copy as `public-index.json` and run the following command.

```powershell
python -B tools/max_registry_content.py ../Max-review --check --index public-index.json
```

This check requires the official Horizon release URLs for the three modules. It checks filenames, sizes, hashes, game, API, side, capabilities, dependencies and revocations. It reports separately whether Horizon lists the proposed pack version and verifies its archive metadata and all 59 requirements if present. It reads the supplied index offline and does not download release assets or submit a listing.

## Tests on 28 December

Horizon Launcher 0.2.147 installed the 59 pins into a private game folder. The signed-in launcher opened the candidate on 0ee5716. With supplied materials we crafted two Resonance Relays and an Infinity Core at a table, saved and reopened with the table and Core intact.

For a separate, fresh profile, [max_content.py](../../tools/max_content.py) applies local data repairs to five pinned archives. Run these commands with the game stopped. Use the installed candidate’s home folder as the source and a separate, unused folder as the destination.

```powershell
python tools/max_content.py SOURCE_HOME NEW_PROFILE
python tools/max_content.py SOURCE_HOME NEW_PROFILE --check
```

The repaired profile ran directly in the client. The same craft and restart passed. Both logs were free of the earlier Blue Crystalite model warning, old noise format error, invalid pool weights and eight unresolved food recipes. The smaller edition omits exchanges for ingredients with no installed provider. Full Max keeps all eight recipes.

The smaller test profile still reports 443 feature placement diagnostics on 0ee5716. Keep these files in local tests. The public archive, original registry pins and [full Max installer](../../docs/max.md) remain independent.
