# Late-game recipes included in Workshop

[Workshop setup](combined.md) · [All data projects](content.md) · [Test results](../tests/late-crafts.json)

An earlier Windows trial added Compact Blocks and Vast Star to Workshop with Outlands. That guest loaded **115 packages** and the server loaded **104** with ten world ZIPs. The two original mod archives stay intact. A local world data pack supplies the recipe changes.

The [complete Workshop setup](workshop-full.md) includes these recipes. Use the individual commands below only for a smaller installation.

## Install before starting the server

1. Follow [Workshop with Outlands](combined.md) through the `bind-combined.py --outlands --apply` step. Leave both programs stopped.
2. In the same repository folder, run the first command to check the exact package set. Run the second command to add both mods and the same recipe ZIP to the server and solo InfinityHarvest worlds.

```powershell
python integrations/recipes/compact.py .\trial
python integrations/recipes/compact.py .\trial --apply
```

3. Optional for fresh worlds only. [Apply the ten ATM10 ore bands](../integrations/materials/README.md#atm10-ore-settings) to both sides. The tool also updates the Capstone dependency required by Valor Core.
4. Use the updated guest and server together. Keep both mods and `zzz_infinity_endgame.zip` enabled for this save.

**Start a fresh world.** An earlier trial save refused to open after Vast Star was removed. The script uses hard links and requires the cache and trial directories on the same drive.

## Compact Blocks

For the regular installer, see [Outlands compression](compression.md). Keep the two setups separate. Workshop combines these exchanges with a Valor Core recipe in one ZIP.

Use a 3×3 crafting grid to compress nine ordinary blocks into the first VastCompressed tier. Put that block in a stonecutter to switch to Compact Blocks. The exchange also works in reverse. Both families keep their normal unpacking recipes. The pack checks each of the first three tiers for 17 materials, covering 51 block pairs.

In the dedicated test, nine andesite became one VastCompressed block. The guest converted it to a Compact Blocks variant and back, then unpacked exactly nine andesite. The other materials have static recipe checks only.

## Vast Star

The original Valor Core requires nine items from Vast Adventures. This optional recipe lets players use a [Frontier Beacon Core](../progression/endgame/README.md) instead, along with eight other ingredients. The other eight Vast Star recipes stay unchanged.

| Left | Middle | Right |
| --- | --- | --- |
| Echo Shard | Dragon’s Breath | Echo Shard |
| Heart of the Sea | Frontier Beacon Core | Heart of the Sea |
| Netherite Ingot | Totem of Undying | Netherite Ingot |

The full installer checks the original archive and both world overlays. It copies the reviewed Valor Core recipe into a local Vast Star archive for both sides. The other 75 entries, including the MIT license, keep their original contents. The registry download and the world ZIPs stay intact. On the [revised build](workshop-full.md#startup-and-graphics), a guest used the Crafting Pad, got one core and an empty glass bottle, then kept both across restart.

With the standalone commands above, Horizon reports the missing item `vastadventures:gem_solar` while reading the mod. The world data pack loads later and supplies the replacement. A connected guest [crafted the Valor Core](images/valor-core.png) and used it in the original Vast Star recipe. The server and client confirmed one star and nine andesite after restart. The test used supplied inputs. Gathering and crafting the entire chain in survival remains unverified.

![Vast Star in the crafting table output on a dedicated server](images/vast-star.png)
