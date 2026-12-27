# Grow more Inferium seeds

[Install Workshop](workshop-full.md) · [Growth samples and crafting slots](../tests/workshop-field.json) · [Field checker](../integrations/agriculture/check_field.py)

**Use ordinary hydrated farmland.** Plant Inferium seeds and stay near the field so it keeps growing. Give the plants plenty of light. In this test, we alternated rows of wheat and Inferium.

![Inferium and wheat at different growth stages beside the crafting table](images/workshop-field.png)

**Save your bone meal for wheat.** A young Inferium plant accepts bone meal but gains no growth. We spent three on a new plant and it stayed at age 0. A ripe Inferium plant refused it and left the stack intact. One use on wheat took it from age 3 to 7. This matches the crop's native rules in Mystical Agriculture 0.2.46.

## Where essence progression stops

**Keep your Inferium for seeds and other early recipes.** Workshop's Mystical Agriculture 0.2.46 has all four recipes that break higher essence down. The [active recipe report](../tests/workshop-economy.json) found no crafting recipe for either Infusion Crystal and no upgrade from Inferium to Prudentium. The same gap affects Tertium, Imperium and Supremium. Giving yourself a higher tier can test a machine, but skips this part of progression. The seed option below only changes harvest drops.

In [ATM10 8.8](https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/10433859), [Mystical Agriculture 8.0.30](https://www.curseforge.com/minecraft/mc-mods/mystical-agriculture/files/10120346) uses one essence on each side of a crystal to make one of the next tier. The pack sets the regular crystal to 500 uses. A master crystal can be reused indefinitely. To check another Workshop build, [run the recipe audit](economy.md#recheck-a-stopped-workshop-profile) and look for `infusion_recipes`. Test crystal wear and reuse in game as a separate step.

## Expand the field

1. Break **eight ripe Inferium plants** at age 7. On ordinary farmland, each returned one Inferium Essence and one seed. Keep those eight seeds to replace the plants you harvested.
2. Harvest a ripe wheat plant for wheat seeds.
3. Put **one wheat seed in the middle** of a crafting table. Fill the other eight slots with one Inferium Essence each.
4. Plant the new Inferium seed. We did this in Survival and kept all eight original seeds. The new plant and those eight seeds survived a full restart.

![Eight Inferium Essence surrounding wheat seeds produce a new Inferium seed](images/inferium-seeds.png)

## Harvest a whole plot

**Wait for every plant to ripen before using Vein Miner.** Holding the grave accent key while breaking one ripe plant cleared our entire 5 by 5 plot, including the young plants. On ordinary farmland we recovered all 25 seeds, but only the ten ripe plants gave essence. For a staggered harvest, release the key and break ripe plants one at a time.

Keep water near Inferium farmland too. On a dry plot, eight of 25 plants disappeared before the speed test. The remaining 17 came up during a 300-tick sprint with random tick speed 400. We recovered 25 seeds. The soil underneath had turned to dirt.

| Soil and crop stages | Essence collected | Seeds collected |
| --- | ---: | ---: |
| Irrigated ordinary farmland, 25 ripe | 25 | 25 |
| Irrigated ordinary farmland, 10 ripe and 15 young | 10 | 25 |
| Irrigated Inferium farmland, 25 ripe | 25 | 31 |

**ATM10 difference.** ATM10 8.8 sets `secondarySeedDrops` to `false` in `mysticalagriculture-common.toml`. The standard Workshop build of Mystical Agriculture 0.2.46 enables the extra seed roll in native code. Six extra seeds were one observed result. Use ordinary farmland to avoid this bonus.

**Two players.** In four attempts, both guests tried to break opposite ends of the same ripe plot at once. The same guest collected all 25 seeds and 25 essence every time. Nothing was left on the ground. The other guest then harvested a fresh plot alone and got the full yield. Agree on how to split the harvest first.

[Measurements](../tests/workshop-harvest.json) came from the dedicated Workshop server with the Core repair. The host placed the crops and supplied light, water and positions. We used random tick speed 500 and two 500-tick sprints for the watered Inferium soil, then one 1,050-tick sprint for ordinary soil. Both guests saw the same growth stages. We restored random tick speed 3 and normal 20-tick play before breaking plants. These accelerated trials measure drops separately from the growth times below.

## Match ATM10 seed drops

For a **fresh Workshop install**, choose this command instead of the standard one if you want a single seed back per harvested plant. The option applies to the whole build, including solo and the dedicated host. All guests and the host should use the same option.

```powershell
python tools/install.py --workshop --trust-native-code --atm-seeds
```

For an **existing Workshop install**, stop the game and host and back up the profile and world first. Run the following on each installation.

```powershell
python tools/repair-workshop.py --trust-native-code --atm-seeds
python tools/install.py --check-workshop
```

Look for **ATM10 (extra seeds disabled)**. The repair preserves an existing [quarry fix](workshop-full.md#prevent-duplicate-quarry-drops). You can add `--safe-quarry` to apply both in one build. It also applies any pending standard Workshop repairs. Omitting an option keeps its installed setting. To return to extra seed drops, restore your backup on all sides.

The seed option changes one constant in the staged [Mystical Agriculture 0.2.46 source](https://github.com/AdLf0208/mystical_agriculture). The installer checks the source before and after the change. On an otherwise current profile the other 32 native projects keep the same source hashes. In a staged upgrade we reused the cached builds and simulated launcher selection. Repeating the repair made no changes. The 13 world packs per side and all 17 configuration files kept their original hashes. Use `python tools/install.py --check-workshop` to verify either build and see which setting it uses. The standard command still allows extra seeds on essence farmland.

For a source and dependency check, run `python tools/workshop-update-lock.py PATH_TO_STOPPED_PROFILE --atm-seeds` on the one-seed installation. Use the folder containing `Workshop`. Include `--safe-quarry` too if you installed the [Builder repair](workshop-full.md#prevent-duplicate-quarry-drops). Omit both flags for a standard installation.

**Two-player test.** On irrigated Inferium farmland, 150 ripe Inferium plants yielded 150 seeds and 150 essence. Another 100 ripe Stone plants yielded 100 seeds and 118 essence. One harvest included both players breaking opposite ends of the same plot. It counted once. One guest broke an immature plant, got its seed back and replanted it. After restarting the host, all 25 plants and both inventories matched.

[Trial details](../tests/workshop-seeds.json) include the initial accelerated growth check. The other plots started ripe to speed up the comparison. These observations cover two crops. Other resource seeds use the same switch but need individual checks.

## How long did it take?

| Observation | Inferium | Wheat |
| --- | ---: | ---: |
| First ripe plant | 9–11 minutes | 10–13 minutes |
| At least 18 of 36 ripe | 22–24 minutes | 23–26 minutes |
| Ripe after about 30 minutes | 28 of 36 | 26 of 36 |

These are rounded observation windows from **one field**. Other fields will vary. The clock measures game ticks at 20 per second. We used tick sprint to run the simulation faster and left the random tick speed at 3. The field had a fixed midday sky. No bone meal or growth accelerators were used during timing.

## Repeat the check

On a disposable world, create a 9 by 9 plot of moist farmland at Y 219, from X 0 to 8 and Z 0 to 8. Put water at the center and a sea lantern over it. Leave row Z 4 clear except for that lantern. Plant Inferium in rows 1, 3, 5 and 7 and wheat in 0, 2, 6 and 8. In our test one Inferium plant came from seed and we placed the other crops at age 0 with commands. Timing began at the end of setup. All harvesting and crafting used Survival controls.

With the Horizon test client running and the field loaded, use the first command to sample your own plot. The second reads the recorded test offline.

```powershell
python integrations/agriculture/check_field.py --ctl PATH_TO_HORIZON_CTL --socket PATH_TO_CONTROL_SOCKET
python integrations/agriculture/check_field.py tests/workshop-field.json
```

Each line of ages in the record reads left to right in increasing X, then increasing Z. The checker tracks each plant between samples and rejects missing plants or falling ages before harvest.
