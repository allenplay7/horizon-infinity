# Nether Trials & Chambers

[Outlands installer](setup.md#add-the-two-atm10-structures) · [Workshop world setup](structures.md) · [Original ATM10 release](https://www.curseforge.com/minecraft/mc-mods/hellish-trials/files/7445277) · [Test record](../tests/structures.json)

![A lantern-lit Nether Trials chamber in Horizon](images/nether-trials.png)

## Add the dungeon to a new world

The local converter reads the exact Nether Trials & Chambers 1.0.5 archive by Aureljz and Kaapre from ATM10 8.8. The original project is marked All Rights Reserved. Obtain the JAR from the publisher and keep both it and the generated ZIP private. Neither is bundled with Horizon Infinity.

Set `$world` as in the [structure setup](structures.md), before opening the world for the first time. Save the downloaded JAR outside the repository. In PowerShell, replace the example JAR path with its actual location.

```powershell
$jar = "D:\Downloads\HellishTrials-neoforge-1.0.5.jar"
python tools/build-nether-trials-local.py $jar "$world\datapacks\nether-trials-local.zip"
```

The tool checks file size and SHA-256. It reads only the mod's data, keeps all 47 templates, and adapts the processor and nine loot tables. The generated ZIP goes in the world's datapacks directory. Do not put a Java mod in Horizon's mod folder.

## What worked

In a disposable world on seed `4242`, use `/locate structure hellish_trials:nether_trial` in the Nether. The trial was near X −608, Z 960. The room at Y 9 had both ordinary and ominous vaults. A search within 76 blocks of the initial survey point found 32 trial spawners and 18 vaults.

- A normal spawner produced its configured 40 mobs. After the nearby cave spiders were cleared, it entered cooldown.
- At a fresh spawner, Bad Omen changed to Trial Omen. A separate ominous spawner produced eight magma cubes, ejected rewards and entered cooldown. An ominous trial key was present among the drops.
- Keys rolled from both spawner loot tables were consumed by the corresponding generated vaults. Both vaults entered the reward ejection state.

These were controlled tests with teleportation, effects and commands to clear mobs and roll loot. Combat balance, every mob attribute, reward frequencies and a full Survival clear are still unverified. Earlier conversions failed to supply usable keys. The corrected version preserves the original 50% key chance in each loot table.
