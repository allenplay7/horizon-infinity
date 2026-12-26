# Early survival technology

These routes use Iron Furnaces Foundry `0.3.5-dev.17`, Mekanism `0.4.0+hz.0342a42`, and the Infinity Materials package included in the native preview. The recipes and machine behavior below were checked in those exact source archives and the installed materials archive. The [survival run](#from-an-empty-inventory) reached Foundry and automatic extraction. A [second Survival run](#workshop-survival) tested Mekanism alongside Vast Ores and Silent's Gems.

## First upgraded furnace

Craft one `ironfurnaces:iron_furnace` in a crafting table. Put a vanilla furnace in the center and eight iron ingots around it. Place the iron furnace and load **one raw copper** and **one coal**. Collect one copper ingot. A standard 200-tick smelting recipe takes 160 ticks at the default iron tier without augments.

If copper is easier to reach, eight copper ingots around a vanilla furnace craft an `ironfurnaces:copper_furnace`. Load one raw iron and one coal. Its default cook time for a standard smelt is 180 ticks. Both starting recipes use vanilla materials available before any mod machine. Smelt the casing metal in a vanilla furnace first.

## First Mekanism product

Make one `mekanism:alloy_infused`. The exact machine and process ingredients are **two vanilla furnaces, four iron ingots, one osmium ingot, one copper ingot, and four redstone dust**. Budget separate tool materials and vanilla smelting fuel to make the ingots. A stone pickaxe worked on regular osmium ore in Workshop. Use an iron pickaxe for the rest of the trip, including redstone. Mine `mekanism:osmium_ore` or `mekanism:deepslate_osmium_ore` in a freshly generated Overworld chunk with [Infinity Materials](../integrations/materials/README.md) loaded. The ore loot tables drop their ore blocks. Smelt the block directly. The native recipe gives `mekanism:ingot_osmium`. Workshop produced `vastores:osmium_ingot`, which worked both in the machine recipe and as a circuit input.

1. Craft the Metallurgic Infuser with the pattern below. `I` is iron ingot, `F` is furnace, `R` is redstone dust, and `O` is osmium ingot.

   ```text
   IFI
   ROR
   IFI
   ```

2. Place and open the Infuser. Put one copper ingot in the processing input, one redstone dust in the far-left infusion slot, and one redstone dust in the far-right energy slot.
3. Take the infused alloy from the output. This port uses **copper** for the alloy. One dust supplies 10 mB of redstone infusion and the other supplies 4,000 FE. One process takes 200 ticks at 20 FE/t, so the first product needs no generator, energy cable, or charged battery.

For a first circuit instead, use one extra osmium ingot in the processing input and **two** redstone dust in the infusion slot. The total for the machine and one circuit is two furnaces, four iron ingots, two osmium ingots and five redstone dust.

## From the Infuser to ore enrichment

For one Enrichment Chamber and its first run, starting before the Infuser, collect **two furnaces, ten iron ingots, four osmium ingots, four glass, four charcoal, 21 redstone dust, and three raw iron**. These totals exclude vanilla smelting fuel, tool materials, and the optional first infused alloy above.

1. Make the Infuser. Run four iron ingots with charcoal infusion to produce four enriched iron. Remove the output and run the enriched iron with the same infusion to produce four steel dust. Each of the eight operations uses one dust in the energy slot. Four charcoal supplies the 80 mB of carbon for the batch. Smelt the steel dust in a normal or Foundry furnace.
2. Craft one Steel Casing from four steel ingots at the corners, one osmium ingot in the center and four glass across the edges. Make two basic control circuits in the Infuser from two osmium ingots and four redstone dust for infusion, with two more dust for energy. Empty the output before switching between recipes.
3. Craft the Enrichment Chamber with two circuits at top and bottom center, two iron ingots to either side of the casing, and four redstone dust in the corners. This port explicitly includes redstone dust in `#mekanism:alloys/basic`, so the four infused alloys that many guides show are optional.
4. Load three raw iron and one dust into the chamber's separate energy slot. Expect four `mekanism:dust_iron` after one default cycle. Smelt the dust into iron ingots.

For repeatable energy, craft a Heat Generator from three iron ingots, one osmium ingot, two copper ingots, two planks and one furnace. Face the generator's output toward the machine or cable. The basic cable batch consumes two steel ingots and one redstone dust and gives eight cables. The coal-powered enrichment fixture used this generator and cable chain. A redstone **block** is rated at 36,000 FE, which exceeds the stock Infuser's 8,000-FE capacity. Use individual dust for these steps.

## Progression gaps

- The native Mekanism archive supplies ore blocks but has no ore generation data of its own. Infinity Materials places the ores in new terrain. Existing explored terrain offers no guaranteed osmium source.
- The packaged osmium ore drops are ore blocks even without Silk Touch. The recipe for smelting raw osmium accepts an existing raw item, but the staged mining and smelting route uses the ore-block recipe. There is no need to obtain the raw item to start.
- Silver on this profile comes from Infinity Materials. Its shapeless recipe takes two iron ingots and one gold ingot per silver ingot. The usual Foundry silver recipe takes four silver ingots at the corners, four plain glass at the edges and an iron furnace in the center. The Allthemodium, Vibranium and Unobtainium furnace and upgrade recipes are gated by the absent Allthemodium mod. Core early recipes have providers for their item tags on the staged profile.

## What has run

The [native network record](../tests/native-network.json) covers supplied-input Foundry smelting, coal-powered Mekanism enrichment through a cable, output routing, silver crafting and an ore survey. The [storage record](../tests/storage.json) covers a stocked Foundry furnace feeding a powered ME cell and an Export Bus. Those records establish machine, crafting or generation behavior with fixtures. The following trial covers mining and charging from an empty inventory.

## From an empty inventory

We played a new single-player Survival world on Horizon `0342a42` with the optional [38-package guest set](trial-build.md), seed 4242, and no server-only AutoPickup. The client controller located resources with block searches, including underground ores. It walked, mined, collected drops and clicked crafting slots using player actions. There were no item grants, teleports, time changes or world edits in this run. Pausing between actions allowed time to inspect the results.

1. Start at (0, 64, 0). Spruce grew near (55, 65, −24). Craft planks, sticks, a workbench and a wooden pickaxe. Collect three cobblestone and upgrade to a stone pickaxe.
2. Mine coal, copper and iron. This run collected nine raw iron and five coal before returning to the workbench. Make two furnaces with 16 cobblestone. Smelt eight iron ingots in one and surround the other with them in the crafting grid.
3. Place the Foundry Iron Furnace. Load two raw copper and coal. Take two ingots. After a full client shutdown and reopen, the same two ingots remained in the inventory and three coal remained in the furnace.
4. Mine five more iron and smelt them. Craft a chest from eight planks, then a hopper from the chest and five iron ingots. Place the hopper directly below the Iron Furnace. Starting with an empty hopper, two raw copper in the furnace produced one, then two ingots in the hopper without manually moving either output. After a second full shutdown and restart, both ingots remained in the hopper and the original two remained in the player inventory.

Inspect the [controller transcript](../tests/journey.jsonl.gz) with a gzip reader. Each JSON line holds one controller action and its reply. [Regression checks](../tests/test_journey.py) inspect the recorded events. They do not replay the game. The transcript records controller actions during play. Opening, saving and closing the client happen separately.

## Workshop Survival

Use the [115-package trial](late-crafts.md) with its ten world ZIPs and seed `4242`. This was an assisted solo run on Windows. Horizon controls searched for blocks, including through walls, and performed movement, tool use and inventory clicks. The player stayed in Survival. No commands, item grants, teleports or clock changes were used in this save.

1. From spawn, walk east to the spruce at `55 65 -24`. Craft a wooden pick, then stone tools. The coal vein near `58 62 -13` supplies the first smelts. Set up a workbench at `62 47 -8` and a furnace next to it.
2. Mine the iron near `61 48 -9` and `60 34 -13`. Five Mekanism osmium ore around `48 34 -20` and `46 34 -9` yielded five Vast Ores ingots. An iron pick and Gearbox Veinminer collected 14 Silent's Gems sapphires near `56 31 -18`. The redstone vein at `56 12 -27` yielded 23 dust.
3. Follow the [Infuser recipe](#first-mekanism-product). Run the copper recipe once, remove the alloy and process two osmium ingots. Collect two basic control circuits. The machine and these three operations used ten redstone dust in total.
4. Craft a Vast Ores hammer from three iron and two sticks. Combine it with one raw iron at a time. Take the hammer back from the grid after each craft. Two raw iron gave four dust. Each dust plus two coal made steel dust. Smelt all four. The Heat Generator recipe also accepted a Vast Ores osmium ingot.

### Automatic iron processing

The same Survival run converted **three raw iron into four ingots**. Set up the line as follows. Keep the front clear so you can open each inventory.

| Position | Block | Setting |
| --- | --- | --- |
| `60 49 -11` | Hopper | Point down into the chamber |
| `60 48 -11` | Enrichment Chamber | Face south. Set Top to In, Bottom to Out, Eject on and Signal ignored. Keep the west FE input enabled. |
| `59 48 -11` | Heat Generator | Face east into the chamber. No cable is needed. |
| `60 47 -11` | Furnace | Insert one coal |
| `60 46 -11` | Hopper | Point down onto solid stone to retain output |

Start at the bottom. Sneak when placing a block against an inventory. Add three raw iron to the upper hopper and three coal to the generator. The furnace received four `mekanism:dust_iron` automatically. After smelting, the lower hopper held four iron ingots. The minimum generator fuel requirement remains unmeasured. After a full restart, the furnace was empty and all four ingots were still in the hopper.

[Download the compressed action log](../tests/workshop-survival.jsonl.gz). To inspect it locally, run `python tools/journey-report.py tests/workshop-survival.jsonl.gz`. The [regression test](../tests/test_journey_report.py) checks the saved observations, including both restarts. The report cannot detect actions outside the recording.

## Storage prerequisites

The [recipe audit](../tests/route-baseline.json) models ingredients and workstations for the 20-package registry profile. AE2 can bootstrap its Charger and Inscriber with the manual Crank. A charged compass can guide the search for a meteorite. The later recipes assume access to meteorite resources. Refined Storage has recipes for the basic parts but its default controller needs a verified external energy feed. The Nexus Miner route needs Nether loot and chance-based casing upgrades.

Recheck using `python tools/check-routes.py PATH_TO_26_4_1_JAR` after building Experimental 2. It reads your local game archive and verified registry packages. A recipe path alone does not demonstrate a powered network or an achievable production rate.
