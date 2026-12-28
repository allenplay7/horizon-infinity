# Craft the Infinity Core

[Install Outlands](setup.md) · [Quest log](quests.html) · [Co-op tests](outlands-multiplayer.md)

Fresh full installs include the two recipes and two extra goals on client and server. They use existing AE2 and Infinity Nexus items. No extra download or native build is needed. Open **Advancements → Infinity Expedition** to follow the 15 goals. The Core is a crafting milestone with no machine function.

## Make two Resonance Relays

Use a crafting table. The quantities below are for **one** Relay.

| Left | Middle | Right |
| --- | --- | --- |
| Empty | Copper Ingot | Empty |
| Redstone Dust | Infinity Nexus Advanced Component | Redstone Dust |
| Empty | Copper Ingot | Empty |

## Make one Infinity Core

| Left | Middle | Right |
| --- | --- | --- |
| Echo Shard | AE2 Engineering Processor | Echo Shard |
| Resonance Relay | Nether Star | Resonance Relay |
| Echo Shard | AE2 Engineering Processor | Echo Shard |

[See the recipe on the test server](images/outlands-core.png)

## Automate the Core with AE2

Use the [AE2 job controls build](outlands-terminal.md#try-job-specific-controls) on a test copy. The registry build has a known crash when you inspect a busy CPU.

1. Craft one Relay at the bench and hold it for the 15 XP reward. Leave the other Advanced Component, two copper and two redstone unused.
2. In a Pattern Encoding Terminal, encode the two grids above on separate blank patterns. Install both patterns in a Pattern Provider beside a Molecular Assembler. Keep the network powered.
3. Store the first Relay, the remaining Relay ingredients, four shards, two processors and a star on the network. In the Crafting Terminal, request **one Infinity Core**. AE2 should make the missing Relay and use both in the final craft.
4. Take the Core out of the terminal for the 50 XP reward. Leaving it in the drive does not count.

In the [assisted solo test](../tests/outlands-chain.json), a 4k crafting CPU and a 16k cell handled the order. The drive kept its 64 oak planks and consumed the exact ingredients above. The player had 225 XP when the Core appeared in storage and 275 after taking it. Both patterns and the chest holding the Core survived restart. Withdrawing the Core again left XP at 275.

## What earns XP

Each player earns 15 XP the first time they hold a Relay and 50 XP the first time they hold a Core. The goals check inventory. A teammate who takes the Core from storage can earn the 50 XP without crafting it. The two goals bring the full quest reward to **261 XP**.

On a Windows server with ten world ZIPs, a Survival guest crafted both Relays and the Core with supplied ingredients. The ingredients triggered 45 XP from the base goals. The first Relay raised the total to 60, the second left it at 60 and the Core raised it to 110. A second guest withdrew the Core and earned 50 XP. The totals held through a restart and repeated withdrawals. Supplying the remaining base items brought the first guest to 261 XP. The saved advancement file confirmed 15 of 15. A [separate assisted solo trip](outlands.md#finding-the-rare-ingredients) used shards from Ancient City chests and a star dropped by the Wither. The [assisted campaign](outlands.md#finding-the-rare-ingredients) also returned five looted shards to the original camp after completing all 15 rewards. Gathering every ingredient in multiplayer still needs testing.

## Check a saved player

From the project folder, replace the example path with the player's JSON file under the world's `players/advancements` directory. The check reads the file locally. It reports milestones without printing player names or unrelated achievements.

```powershell
python tools/check-expedition.py "PATH_TO_PLAYER.json" --outlands-complete
```

Use `--core-complete` for just the two Core goals or `--base-complete` for the original 13. To omit the quest line and both recipes from a **new** setup, use `--no-expedition` on both sides. Keep existing worlds on their original profiles.
