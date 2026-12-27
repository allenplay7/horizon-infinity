# Repair shared DimStorage chests

[Workshop setup](workshop-full.md) · [Two-player checks](workshop-pair.md) · [Source pins](../pack/workshop-dimstorage.json)

**Keep both ends of a DimStorage channel in one dimension until you update.** In the old Workshop build, sending items across dimensions could delete them. Withdrawing a stack could also leave a second copy behind. This affects DimStorage Dimensional Chests. EnderStorage uses different code.

## Update an existing Windows Workshop

Close the game and stop the dedicated server. Back up saves first. Open PowerShell in the latest extracted Horizon Infinity folder and run the following commands.

```powershell
python tools/repair-workshop.py --trust-native-code
python tools/install.py --check-workshop
```

The same command includes the [ME terminal update](workshop-terminal.md). Run the repair again if you installed the earlier player-click fix. That version still allowed two hoppers in different dimensions to take the same last item.

Use this for the **Horizon Infinity Workshop** profile created by the installer. The repair verifies your current build, reuses or compiles the revised engine, then updates the same launcher profile and its local server. Native code runs with your Windows account permissions. Keep the guest clients and server on the same build.

New installs using `--workshop` include the change. Regular Outlands doesn't include DimStorage. The patch cannot recover items that went missing before repair. Check your last good backup if you already lost items.

## What failed

On a local dedicated server we linked two chests on an empty public channel. A Powah solar panel powered the Overworld XNet controller. The other chest sat above a locked Nether hopper. The source barrel emptied, yet 16 lapis vanished with the chest open, then four with it closed and four more with a guest in each dimension. Separating the frequencies let four lapis through. Relinking the chests with the hopper removed still lost the next four. A Nether guest took the original four while both chests kept displaying four. Two chests in the Overworld accepted the same four-item transfer correctly.

Horizon lets a mod read a loaded chest in another dimension. Its inventory transaction can only write to the active dimension. DimStorage recorded rejected writes as if they had landed. On the next tick, it treated the unchanged inventory as a new edit.

The [Workshop patch](../tools/workshop-dimstorage.py) keeps the last confirmed contents for remote chests. They pick up changes from the shared inventory when they tick. In the same dimension it checks the chest identity, frequency and slot contents before recording a successful write.

A first test patch fixed single withdrawals but still let two players take the same eight items at once. The revised patch checks clicks against the shared inventory. If the chest is behind, the click is refused. Wait for the contents to refresh before trying again.

## Two players on the repaired build

We ran the [repair tool](../tools/repair-workshop.py) on a stopped test installation. The launcher compiled the revised native projects and verified 35 libraries. A second run recognized the repaired profile. This first multiplayer check used `native-0342a42-536d94e902f9`. That build still needs the hopper update below. Check the [current source hash](../pack/workshop-dimstorage.json) or run `--check-workshop` with the latest installer. The mod's version label still reads 0.2.37.

Both Survival guests tried to shift-click a single stack of 12. We checked both menus, both server inventories and both chests after each attempt. The winner put the stack back before the next round.

| Timing | Attempts | Overworld won | Nether won | Lost or doubled stacks |
| --- | ---: | ---: | ---: | ---: |
| Requests sent together | 12 | 0 | 12 | 0 |
| Overworld request sent 8–48 ms earlier | 12 | 7 | 5 | 0 |

XNet moved four batches of 12, 12, 24 and 16 lapis. The guests took the first two batches and stored them separately. A click during the third batch took nothing while the hopper was running. The hopper collected all 24. We locked it before the last batch.

| Location | Before restart | After restart |
| --- | ---: | ---: |
| Overworld guest's barrel | 12 | 12 |
| Nether guest's barrel | 12 | 12 |
| Hopper output barrel | 24 | 24 |
| Shared channel, counted once | 16 | 16 |
| Input barrel and hopper | 0 | 0 |
| **Total** | **64** | **64** |

| Overworld | Nether |
| --- | --- |
| [![Overworld chest showing 16 lapis](images/workshop-dimensional-overworld.png)](images/workshop-dimensional-overworld.png) | [![Nether chest showing the same 16 lapis](images/workshop-dimensional-nether.png)](images/workshop-dimensional-nether.png) |

## Two hoppers on the same channel

**Update even if you already installed the earlier player-click fix.** Two vanilla hoppers could take the same last item before the remote chest refreshed. A hopper now waits when either chest involved in its move has stale contents or has yet to finish its first tick. Both hoppers can draw from the shared channel. Their share of the output can be uneven.

The in-place update to `native-0342a42-27f524e6034b` kept both guest saves. The dedicated server used a barrel above each input hopper. Each hopper fed a Dimensional Chest. A second hopper below that chest pointed east into an output barrel. Redstone locked the upper and lower hoppers separately.

We loaded both ends of four channels and released both output hoppers on the same tick. The earlier build turned four single nuggets into five. On the revised build each pair collected exactly one. The check also passed on four newly placed pairs with different placement orders.

Each channel then received seven nuggets from the opposite end, 13 from both ends together and another 11 with the outputs running. We locked the outputs before adding the last one to four nuggets per channel. The counts below survived a full server restart.

| Public channel | Overworld barrel | Nether barrel | Still shared | Total |
| --- | ---: | ---: | ---: | ---: |
| 4280 | 18 | 14 | 1 | 33 |
| 4281 | 17 | 15 | 2 | 34 |
| 4282 | 18 | 14 | 3 | 35 |
| 4283 | 17 | 15 | 4 | 36 |
| **All four** | **70** | **58** | **10** | **138** |

After restart both guests competed for the same 16 lapis in 24 more rounds. Each round produced exactly one winner. The Overworld guest won three and the Nether guest won 21. The two server logs had 58 and 62 warnings and zero errors.

All 16 hoppers and eight input barrels were empty. The [saved-world check](../integrations/automation/check_hoppers.py) also compared the eight physical chests with the shared inventory file. [Recorded counts and guest checks](../tests/workshop-hoppers.json) include the placement test and the second round of competing player withdrawals.

```powershell
python integrations/automation/check_hoppers.py PATH_TO_TEST_WORLD
```

## Limits and repeat checks

These runs used loaded chunks on a local server. [Two XNet controllers passed a separate transfer and capacity test](workshop-xnet.md#what-passed). Use one extractor for other modded pipes until their simultaneous transfers have been tested. They can bypass the vanilla hopper check. Drag operations, tablets, tanks, unloading during a move and internet latency remain unverified. The two original player test logs recorded 62 and 61 warnings, including skipped world generation data. Neither logged an error.

[Recorded inputs, commands and saved slots](../tests/workshop-dimensional.json) · [Closed-save checker](../integrations/automation/check_dimensional.py)

The player checker is for the recorded lapis test layout and guest names. It reads the Overworld and Nether chunks, the shared inventory file and both guest saves. Stop the server first. Run the following from the project directory with the path to the test world.

```powershell
python integrations/automation/check_dimensional.py PATH_TO_TEST_WORLD
```
