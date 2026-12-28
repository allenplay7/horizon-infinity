# From salt rock to Mekanism salt

Workshop players can turn **one mined salt rock into two Mekanism salt**. This route uses Expanded Delight on Horizon. The [ATM10 8.8 ore settings](atm-settings.md) still lack a matching Mekanism salt block.

## Make the first two salt

1. Look for Expanded Delight Salt Ore under the ocean. We mined a natural deposit at Y 40 with a stone pickaxe and picked up one Salt Rock.
2. At a crafting table, put cobblestone, a stick and cobblestone across the top. Put one more cobblestone in the center. Place the Mortar and Pestle and use the rock on it. You get two Ground Salt.
3. Put both Ground Salt in a Chemical Oxidizer. Power it and route its output into a Basic Chemical Tank. Our oxidizer faced north with the tank immediately west.
4. Run Basic Pressurized Tubes from the tank to the top of a Chemical Crystallizer. The oxidizer makes 15 mB of brine per Ground Salt. The crystallizer turns each 15 mB into one Mekanism salt.

Feeding a finished salt back through the machines returns one salt and costs power. Mine another rock to increase your supply.

## Use the Infinity Nexus Miner

Fresh full Workshop installs include the block tag `#c:ores/salt`. It covers normal and deepslate Expanded Delight salt ore. This change leaves terrain generation alone. The broader `#c:ores` check still failed for the tested block.

For an older install, close the game and host, back up your saves and [review the Workshop repair](workshop-terminal.md#update-workshop). Use the same pack revision on every machine. From the pack checkout run

```powershell
python tools/repair-workshop.py --trust-native-code
python tools/install.py --check-workshop
```

Look for **Workshop salt ore tag installed**. The tag uses the existing Regions recipe ZIP. It requires no change to the Mekanism multiplier.

Our test Miner assembled with 52 Iron Structure blocks and a level 4 Logic Component. We supplied each ore variant separately in the sampling area. Each produced one Mekanism salt and used one point of component durability. This test covers the Miner with a known ore sample.

## What the two players tested

We used coordinates, teleports, a cleared passage, supplied crafting materials, machinery, fuel and controlled ticks on a private server. The first player mined the rock in Survival, crafted the mortar, ground the rock and moved both Ground Salt into the oxidizer. A separate supplied input calibrated the machines.

| Run | Oxidizer | Crystallizer | Result |
| --- | ---: | ---: | --- |
| Supplied Ground Salt | 8,000 FE | 45,120 FE | One salt after a restart at seven powered ticks |
| One mined rock | 16,000 FE | 90,240 FE | Two additional salt |
| One finished salt | 8,000 FE | 45,120 FE | One salt returned |

The [optional Mekanism build](workshop-full.md#mekanism-upgrade-settings) used a world multiplier of 16 over a profile value of 10. With one Speed Upgrade the crystallizer took 141 powered ticks per salt. Standard Workshop uses 10, so expect different timing and energy use.

Both guests saw the crystallizer output change at ticks 141 and 282. The second guest collected the three salt, fed one back and stored two. After returning to the standard build and restarting, the barrel held five including three from earlier tests. The crystallizer held one and the Miner held two.

[Recorded inputs and results](../tests/workshop-salt-line.json) · [Mining and machine checks](../tests/test_workshop_salt_line.py) · [Multiplayer and save checks](../tests/test_workshop_salt_processing.py)
