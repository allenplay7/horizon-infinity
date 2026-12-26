# Extra structures for Workshop

The regular [Outlands installer](setup.md#add-the-tested-extras) includes Small Structures by default alongside Warship and Nether Trials. The instructions below cover the larger native trial.

[Illager Warship](warship.md) and [Nether Trials & Chambers](nether-trials.md) use the original releases from ATM10 8.8. [Small Structures](https://modrinth.com/datapack/small-structures/version/OcSVVBbP) adds camps and ruins beyond ATM10. All three are manual options for this Workshop trial. The fresh full Outlands installer includes them automatically, with `--no-small-structures` available on both client and host.

![Illager Warship among icebergs on seed 4242](images/warship.png)

## Before first launch

Finish [Workshop with the late-game recipes](late-crafts.md), then stage the extras before starting the world. Use the existing native build. For a dedicated server, run these commands from the repository root. Download the [pinned Nether Trials JAR](https://www.curseforge.com/minecraft/mc-mods/hellish-trials/files/7445277) and adjust its path below. Each addition is optional. Run the Small Structures check last so it can inspect the other ZIPs.

```powershell
$profile = ".\trial\server"
$world = "$profile\InfinityHarvest"
python tools/stage-warship.py $world --fetch --apply
python tools/build-nether-trials-local.py "D:\Downloads\HellishTrials-neoforge-1.0.5.jar" "$world\datapacks\nether-trials-local.zip"
python tools/stage-supplements.py $profile $world --pack small-structures --apply
```

For a solo game, link the ten Workshop ZIPs from the server folder after adding the late-game recipes and before installing any of the three extra structure packs. These paths must be on the same drive. Run the three Python commands above with these solo paths after creating the links.

```powershell
$profile = ".\trial\client"
$world = "$profile\saves\InfinityFleet"
$dest = New-Item -ItemType Directory -Path "$world\datapacks" -ErrorAction Stop
Get-ChildItem ".\trial\server\InfinityHarvest\datapacks" -Filter "*.zip" -File |
    ForEach-Object { New-Item -ItemType HardLink -Path (Join-Path $dest.FullName $_.Name) -Target $_.FullName }
```

Warship and Small Structures support preview by omitting `--apply`. The Nether Trials converter always writes the specified ZIP. The Small Structures installer checks pinned publisher hashes, structure dependencies and resource overlaps with the staged profile. Keep shared ZIPs unchanged. Leave the same packs enabled whenever you reopen the world.

## What generated

The 115-package Windows client ran with 12 world ZIPs for the ship and camps. Adding Nether Trials brought the count to 13. A guest joined the 104-package dedicated server with all 13 ZIPs installed on the server. On seed `4242`, try these commands in a disposable test world with commands enabled.

| Search | Result near spawn |
| --- | --- |
| `/locate structure illagerwarship:warship` | Ocean at X −640, Z −576. The ship had three chests, eight barrels and 16 nearby pillagers. |
| `/locate structure small_structures:cold/camp` | Snowy taiga at X −464, Z 544. A campfire and seats generated near the trees. |
| `/locate structure small_structures:regular/camp` | X 96, Z 576. A lit campfire generated at Y 118. |
| `/locate structure hellish_trials:nether_trial` in the Nether | X −608, Z 960. [Spawner and vault tests](nether-trials.md) |

![Campfire with snow-covered log seats](images/snow-camp.png)

[Trial details](../tests/structures.json) · [Review the four extra candidates](../pack/supplements.json)

Both camps and the ship generated in the corrected world. After a full restart the sampled chest and barrel still held their items and the pillager count stayed at 16. On the dedicated server, a guest saw both ship containers, the campfire, a trial spawner and both vault variants. After the server restarted, the guest rejoined in the same Nether room. Other Small Structures variants and multiplayer loot balance still need testing. Amplified Nether changes the resource distribution. Better Bites needs more client assets, and Silly Eatables alters food progression. Those three stay disabled.
