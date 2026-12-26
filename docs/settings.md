# Configuration reference

[Compare with ATM10 8.8](atm-settings.md) · [All Workshop settings and fixed behaviors](workshop-config-index.md) · [Review the data packages](content.md)

For Experimental 4, run `python tools/generate-configs.py PATH_TO_PROFILE --outlands` before first launch. The installer does this automatically. Enchantment Descriptions follows the ATM10 books-only setting and remains enabled by default. The [Outlands controls and layout](../configs/outlands-hud.json) place the map at the [lower right](outlands-hud.md) and separate the meter key from the map key. Both [WASM JEI editions](outlands-viewer.md) get ATM10 limits of 99 rows and 18 columns. These are maximums. Existing files are preserved. Item Scroller and Better Double Doors retain their own rule files because ATM10 8.8 supplies no matching overrides. Workshop's native JEI and Mekanism also have verified port defaults that require no new config files. [Installed config checks](atm-settings.md#check-your-profile) · [Source defaults](atm-settings.md#additional-verified-defaults)

The original field inventory covers **39 distinct package IDs** across the base pack, Experimental 2, the ten-native-mod trial and the field overlay. Papillon Compass is shared by the expansion and candidate list. The references describe pinned versions and include packages whose behavior is fixed or defined by data.

| Index | Packages | Contents |
| --- | ---: | --- |
| [Base settings](../configs/settings.json) | 15 | Observed files, defaults and pack-recommended values where available |
| [Expansion settings](../configs/expansion.json) | 5 | AutoPickup's server file, Horizon settings and worldgen data |
| [Trial settings](../configs/trial-settings.json) | 19 | Native, field-overlay and original content records, with source evidence and migration notes |

The trial index is reference data. Each package has a version, scope, supported surfaces, limitations, migration notes and evidence. A file path is relative to the game's config directory unless a world-level override is active. An empty settings array means the audited package exposes no settings surface. A null file marks a control, item, environment variable or Horizon-owned setting. The config generator uses its existing base and expansion indexes.

## Editable trial settings

| Package | Where to change settings | What the pin supports |
| --- | --- | --- |
| Iron Furnaces Foundry | Host or dedicated server `config/ironfurnaces_foundry.json` | Furnace tiers, capacity, cook speed, generator rates, batch limits and light updates. Generated compatibility keys can lack a reader in this port. |
| Mekanism | Host or dedicated server `config/mekanism/heat-generator.json` | Four Heat Generator parameters. The port consumes its own JSON schema. |
| Lootr | Host or dedicated server `config/lootr-server.conf` and each guest's `config/lootr-client.conf` | Conversion filters, timers, comparator behavior, claim visibility permission and server particle policy. Guests can independently mute the three cue types. |
| Right-Click Crops | Horizon mod settings read by the active host | All sixteen plant-family switches default to enabled. Changing a remote guest's setting does not update the dedicated server profile. |
| Trinkets and Things | Each client's Horizon controls | The Trinkets menu defaults to **G**. The Things socks toggle defaults to **Caps Lock**. |
| Occultism | In-game Book of Calling controls | Per-item spirit assignment, mode, work area and links. Machine and spirit defaults are compiled into this port. |
| YUNG's Bridges | Server process environment | Optional log switch and a placement diagnostic for controlled tests. Keep both unset during ordinary play. |

Server registrations first read an existing world-specific file under `serverconfig/` and otherwise use the corresponding profile's `config/` file. Client registrations apply to the local profile. Compare both locations when moving a dedicated world or an integrated host profile. Retain current player settings, inventories, advancement progress and world data when testing an upgrade. Keep the profile's package versions and dependencies together. Back up saves before changing settings that affect existing contents, claims or equipment.

The fixed or data-only packages include Easy Magic, Grind Enchantments, Universal Bone Meal, Mo' Structures, Wearable Lanterns, the Infinity Core prototype, the four Expedition advancement packages and the Infinity Materials add-on. Their JSON entries describe where behavior comes from and what to preserve during migration.

Defaults come from packaged registration code, manifests, data, and generated files where available. A source default establishes the declared setting, while a loopback test establishes only the feature exercised. [Install and reuse profiles](setup.md) · [Native trial results](trial-results.md) · [Known limitations](limitations.md)
