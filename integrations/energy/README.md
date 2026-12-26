# Starter Powah workshop

Craft a **Starter Furnator, Starter Energy Cell and 12 Starter Energy Cables** from Overworld materials. Enable the Infinity Power overlay on both sides of the Powah trial. It supplies the Dielectric Casing recipe used by the Furnator and cell. The other recipes come from [Powah 0.2.78](https://github.com/horizon-rust/horizon-mods/releases/tag/powah-0.2.78), pinned in the [Harvest lock](../../pack/harvest.json).

## Shopping list

| Gather | Amount |
| --- | --- |
| Iron ingots | **20** when crafting a bucket, **17** if you already have one |
| Copper ingots | **8** |
| Redstone dust | **9** to make one block |
| Cobblestone | **8** to make one furnace |
| Coal or charcoal | **3** for paste, plus **1** to test the Furnator |
| Clay balls | **2** |
| Lava | One source collected in the bucket |

The lava-bucket paste recipe costs **zero blaze powder** and gives enough paste for the entire workshop. Iron totals include one batch of bars and one batch of nuggets.

## Craft in order

1. Make a bucket from three iron ingots and fill it with lava. Combine the lava bucket with three coal or charcoal and two clay balls to make **24 Dielectric Paste**.
2. Craft **16 iron bars** from six ingots and **nine iron nuggets** from one ingot. Make a furnace and a redstone block.
3. Craft one batch of **eight vertical Dielectric Rods** and one batch of **eight horizontal rods**. Each batch takes six paste and three bars. Rotate two vertical rods by crafting each alone. Keep **10 horizontal** and **four vertical** rods for the recipes below, with two vertical rods left over.
4. Make **four Basic Capacitors** from four iron ingots, two paste and the redstone block. Craft each capacitor alone to make **eight Tiny Basic Capacitors**. Seven go into the starter machines and the cable batch.
5. Make **two Dielectric Casings** with the Infinity Power recipe. Craft a Furnator, a cell and a batch of 12 cables using the patterns below.

Each slash starts a new row of the crafting grid. A dot is an empty slot.

| Craft | Pattern | Materials |
| --- | --- | --- |
| Vertical rods ×8 | `PBP / PBP / PBP` | **P** paste, **B** iron bars |
| Horizontal rods ×8 | `PPP / BBB / PPP` | **P** paste, **B** iron bars |
| Basic capacitors ×4 | `.IP / IRI / PI.` | **I** iron ingot, **P** paste, **R** redstone block |
| Dielectric Casing ×1 | `CHC / VIV / CHC` | **C** copper ingot, **H** horizontal rod, **V** vertical rod, **I** iron ingot |
| Starter Furnator ×1 | `PPP / TDT / PFP` | **P** paste, **T** tiny capacitor, **D** casing, **F** furnace |
| Starter Energy Cell ×1 | `ITI / TDT / ITI` | **I** iron ingot, **T** tiny capacitor, **D** casing |
| Starter Energy Cables ×12 | `HHH / NTN / HHH` | **H** horizontal rod, **N** iron nugget, **T** tiny capacitor |

The workshop leaves **five paste, two vertical rods, one tiny capacitor, 10 bars and seven nuggets** for later builds.

## Check the first charge

Place the Furnator and cell with one Starter Energy Cable between them. Add the extra coal or charcoal to the Furnator and check that the cell's stored energy rises. Save, reopen the world and check that the cell retains charge. Those steps exercise the generator and transfer path directly. The shopping list and recipes were checked offline against the pinned archive, with the casing supplied by this overlay.

Run the offline checks from the pack repository with `python -m unittest discover -s tests -p test_power.py`.
