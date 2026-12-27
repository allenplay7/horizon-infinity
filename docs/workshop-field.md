# Grow more Inferium seeds

[Install Workshop](workshop-full.md) · [Growth samples and crafting slots](../tests/workshop-field.json) · [Field checker](../integrations/agriculture/check_field.py)

**Use ordinary hydrated farmland.** Plant Inferium seeds and stay near the field so it keeps growing. Give the plants plenty of light. In this test, we alternated rows of wheat and Inferium.

![Inferium and wheat at different growth stages beside the crafting table](images/workshop-field.png)

**Save your bone meal for wheat.** A young Inferium plant accepts bone meal but gains no growth. We spent three on a new plant and it stayed at age 0. A ripe Inferium plant refused it and left the stack intact. One use on wheat took it from age 3 to 7. This matches the crop's native rules in Mystical Agriculture 0.2.46.

## Expand the field

1. Break **eight ripe Inferium plants** at age 7. On ordinary farmland, each returned one Inferium Essence and one seed. Keep those eight seeds to replace the plants you harvested.
2. Harvest a ripe wheat plant for wheat seeds.
3. Put **one wheat seed in the middle** of a crafting table. Fill the other eight slots with one Inferium Essence each.
4. Plant the new Inferium seed. We did this in Survival and kept all eight original seeds. The new plant and those eight seeds survived a full restart.

![Eight Inferium Essence surrounding wheat seeds produce a new Inferium seed](images/inferium-seeds.png)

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
