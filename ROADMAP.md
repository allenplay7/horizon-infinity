# Release gates

| Channel | Requirement |
| --- | --- |
| Experimental | Exact registry pins, static checks and disposable profile evidence. |
| Beta | Reproduce installation on a second machine, verify that progression ingredients are obtainable and rewards persist, validate recipe discovery, automated transfers and migration. |
| Stable | Verify long sessions, performance, saves, world generation and multiplayer across supported platforms. Resolve all critical issues. |

## Registry progress

[Outlands RC2](registry/README.md) is listed. The early Survival test covers mining, crafting and compression across a restart. [Two local guests](tests/registry-listed.json) transferred a gathered item and rejoined with matching inventories. Repeat on a second prepared computer with authenticated players over a real network. The [full Outlands ingredient audit](docs/outlands.md#survival-route-to-the-infinity-core) covers 15 milestones. [Survival testing](docs/outlands.md#what-worked-in-survival) reached seven milestones without grants, recovered all four AE2 presses and powered an Inscriber. A [separate farm and crafting test](docs/outlands.md#grow-more-certus) used 100 harvested Certus to complete Pattern workshop and Bulk grid with supplied materials. An [assisted copy](docs/outlands.md#assisted-playthrough) finished all 15 milestones and crafted the Core. A [continuation of the seven-goal run](docs/outlands-core.md#automate-the-core-with-ae2) finished all 15 with assistance, including an AE2 order for the second Relay and the Core. Track supplied ingredients separately and keep checking their sources in play. The [two-player portal run](docs/outlands-multiplayer.md#taking-a-portal-with-a-friend) verified Nether and End progression with assistance, including shared victory and re-entry. Continue testing machine drops and storage under load.

## Foundation blockers

- Foundry 0.3.4 and Lootr 0.4.7 target 26.3 and separate builds. The public registry pins lag the [Foundry dev.17](https://github.com/allenplay7/iron-furnaces-horizon/releases/tag/foundry-v0.3.5-dev.17) and [Lootr](https://github.com/allenplay7/lootr-horizon/releases/tag/v0.4.7%2Bhz.0342a42) 0342a42 previews. Both native previews passed [limited multiplayer tests](docs/results.md). Choose a single Iron Furnaces provider. Never combine the two ID sets.
- Mekanism Horizon 0.6.0 targets 4d72ee1. Validate a matching native runtime and addon pair before promotion.
- Infinity Nexus Cables 1.0.1 duplicates fluid and gas crafting inputs at tiers 2–4. Require unique gas inputs and rerun the scanner before admission.
- Verify AE2 storage and automation from survival resources. Confirm energy transfer to miners. Four JEI lookups and a Foundry-to-ME import/export cycle passed. The [Workshop terminal test](docs/workshop-terminal.md) passed wired recipe transfer and two-pattern autocrafting across restart. [Two guests transferred recipes from shared storage and rejoined](docs/workshop-terminal.md#two-players-sharing-one-cell). [Two CPU orders from a wireless terminal](docs/workshop-wireless.md) survived a solo restart. [Two handhelds kept separate grids through reconnect](docs/workshop-wireless.md#share-a-wireless-network-with-a-friend). [A 24-chest order](docs/workshop-wireless.md#travel-during-a-crafting-job) survived chunk unloading, Nether travel by command and an AE2 update. On a dedicated server, [two players shared an order and returned materials on cancellation](docs/workshop-terminal.md#two-players-using-one-crafting-cpu). The [shared CPU display](docs/workshop-terminal.md#keep-the-cpu-display-in-sync) stayed in sync after the fix. Check normal portal travel and remote connections. Exercise upgrades only on copies.
- Review withdrawn projects separately and respect upstream distribution decisions.

## Later milestones

0.2–0.4 cover storage, resource generation, tags and recipe balancing. Test for duplication loops before allowing conversions. 0.5–0.8 cover in-game quests and rewards, agriculture, magic, exploration, chemical and nuclear systems, mass production and an original endgame. 0.9–1.0 require parity audits, save migration, benchmarks and a sustained multiplayer run. Mod counts depend on compatible reviewed ports.
