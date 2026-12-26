# Illager Warship local trial

For a fresh regular launcher profile, use the [Outlands option](setup.md#add-the-two-atm10-structures). The steps below cover manual setup.

Illager Warship 1.0.1 by Wario appears in ATM10 8.8 as CurseForge project 1091632, file 6561660. Its NeoForge 1.21.1 manifest declares the Academic Free License v3.0 (AFL-3.0). The original JAR and generated datapack are for local use in this trial. Keep both out of pack releases. [Original release](https://www.curseforge.com/minecraft/mc-mods/illager-warship/files/6561660) · [AFL-3.0 text](https://opensource.org/license/afl-3-0)

Use an existing empty world directory containing only its pre-populated `datapacks` directory. Run from the repository root with the client or server stopped. Omit `--apply` to preview. Supply `--jar PATH-TO-JAR` instead of `--fetch` if you already have the pinned release.

```powershell
python tools/stage-warship.py PATH-TO-NEW-WORLD --fetch --apply
```

The tool checks the original archive’s exact size and SHA-256, then writes one structure definition, its placement set, its start pool, and the template that pool references. The local ZIP has 26.4.1 datapack format 129.0 and qualifies the nine ocean biome names with `minecraft:`. It also normalizes the processor’s structure-block entry for Horizon 0342a42. It uses built-in jigsaw placement and needs no native build. The output uses the `illagerwarship` namespace, and the tool refuses a duplicate resource from an existing world datapack or an overwrite of a different local ZIP.

Create the disposable world with the ZIP enabled. Confirm with `/datapack list enabled`, then use `/locate structure illagerwarship:warship` and inspect newly generated ocean chunks. Check structure placement, mobs, and saved container loot. The template retains older entity tags and prefilled loot. The first conversion allowed command placement but failed natural structure searches. Explicit biome namespaces fixed generation on the same seed. [Results and screenshots](structures.md) include a restart check for the crew and sampled containers.
