# Lootr personal advancements

**Fresh Workshop + Outlands builds** use [the verified port fix](https://github.com/allenplay7/lootr-horizon/blob/4b6f937/docs/QA-ADVANCEMENT-ADMISSION-0342A42.md). The server awards only the exact bundled definitions. An edited file opts its ID out of the fallback. The Frontier ladder remains independent. [Test results](../../docs/workshop-full.md#personal-loot) · [Source hashes](../../pack/workshop-lootr.json)

## Original archive

Lootr `0.4.7+hz.0342a42` ships nine advancement definitions. Horizon `0342a42bd8279d6d5ba4b06ef6f3271b797f5667` skips all nine on the dedicated server because the advancement validator cannot resolve Lootr's custom triggers. The original archive is affected. Personal containers and claim persistence passed the [two-client test](../../docs/results.md). Later [Workshop checks](../../docs/workshop-checks.md) verified the custom statistic.

## Cause

Lootr's `src/lib.rs` registers the `lootr:looted` statistic and calls `advancements::opened` after a player's personal menu opens. In `src/advancements.rs`, opening a personal container dispatches one of `lootr:chest_opened`, `lootr:trapped_chest`, `lootr:barrel_opened`, or `lootr:shulker_opened`. A first claim increments the player's statistic and dispatches `lootr:score` with the resulting total. Subsequent opens of the same claim can satisfy the container-type criterion without incrementing that total.

Horizon supports custom trigger dispatch in `crates/horizon-client/src/game/modding/native_criteria.rs`. Its SDK describes the ordinary advancement JSON format under **Advancement triggers** in `crates/horizon-mod-vocab/src/hooks/notes.rs`. The loader takes a different path. `Fields::advancement` in `crates/horizon-client/src/game/administration/functions/registry_graph/fields.rs` requires each trigger to be present in the `minecraft:trigger_type` registry. That registry comes from Horizon's exported built-in IDs, and this pin exposes no data directory or mod registrar API for adding criterion trigger IDs. `Graph::skip_mod_files` in `registry_graph.rs` then drops the affected mod files.

An offline check matched the nine files skipped in the dedicated server log to the nine files in the native archive and the extracted source. All five trigger IDs matched Lootr's dispatch code. A data-only replacement cannot observe the successful personal-menu event or reproduce the complete set of original criteria. The port fix changes the definitions and server event handling together.

## Pack milestones

[Frontier 0.1.1](../../progression/README.md) reads the saved `lootr:looted` custom statistic with a player predicate on `minecraft:tick`. The pack awards its own five XP-free advancements. It does not dispatch or register any custom triggers. Container type and another player’s private contents cannot be inferred from that statistic. [Workshop checks](../../docs/workshop-checks.md)

## Fix and acceptance checks

Have Horizon expose mod-owned criterion trigger registration to the registry graph before validating advancement data. Register Lootr's five IDs through that API. Preserve identifier validation and the rejection of unknown IDs, including invalid vanilla triggers. Add a loader regression test that accepts a registered custom trigger and continues rejecting an undeclared custom trigger, then fires the accepted trigger through the SDK and checks the player's actual advancement progress. The existing dispatcher tests supply advancement definitions directly and bypass registry admission.

On a new disposable server using the corrected build:

1. Boot and reload the server with the unchanged Lootr advancement JSON. Require all nine definitions to load on both passes. Run the negative case in a separate test pack with a deliberately undeclared custom trigger and verify the validator rejects that entry.
2. Use two players and a prepared Lootr chest. After the first player opens it, check that this player has `lootr:root` and `lootr:1chest` and that the second player still has empty progress. Reopen the same claim and verify the `lootr:looted` statistic stays at one. Have the second player open the same chest and verify separate progress and separate loot. Repeat for barrel, trapped chest, and shulker milestones. A normal chest must award none of these milestones.
3. Use fresh personal claims to check milestone boundaries. The `10loot`, `25loot`, `50loot`, and `100loot` advancements should be absent one claim before their thresholds and granted at those thresholds, without operator grants or reuse of the same claim to advance the count.
4. Confirm both players' claim markers and advancement progress after a save and restart. Inspect the player-specific advancement screen and stats or use selectors such as `@a[name=TestOne,advancements={lootr:1chest=true}]`. Check the server log and the other client's chat for absence of advancement broadcasts.
