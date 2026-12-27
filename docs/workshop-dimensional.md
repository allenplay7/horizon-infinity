# Repair shared DimStorage chests

[Workshop setup](workshop-full.md) · [Two-player checks](workshop-pair.md) · [Source pins](../pack/workshop-dimstorage.json)

**Keep both ends of a DimStorage channel in one dimension until you update.** In the old Workshop build, sending items across dimensions could delete them. Withdrawing a stack could also leave a second copy behind. This affects DimStorage Dimensional Chests. EnderStorage uses different code.

## Update an existing Windows Workshop

Close the game and stop the dedicated server. Back up saves first. Open PowerShell in the latest extracted Horizon Infinity folder and run the following commands.

```powershell
python tools/repair-workshop.py --trust-native-code
python tools/install.py --check-workshop
```

Use this for the **Horizon Infinity Workshop** profile created by the installer. The repair verifies your current build, reuses or compiles the revised engine, then updates the same launcher profile and its local server. Native code runs with your Windows account permissions. Keep the guest clients and server on the same build.

New installs using `--workshop` include the change. Regular Outlands doesn't include DimStorage. The patch cannot recover items that went missing before repair. Check your last good backup if you already lost items.

## What failed

On a local dedicated server we linked two chests on an empty public channel. A Powah solar panel powered the Overworld XNet controller. The other chest sat above a locked Nether hopper. The source barrel emptied, yet 16 lapis vanished with the chest open, then four with it closed and four more with a guest in each dimension. Separating the frequencies let four lapis through. Relinking the chests with the hopper removed still lost the next four. A Nether guest took the original four while both chests kept displaying four. Two chests in the Overworld accepted the same four-item transfer correctly.

Horizon lets a mod read a loaded chest in another dimension. Its inventory transaction can only write to the active dimension. DimStorage recorded rejected writes as if they had landed. On the next tick, it treated the unchanged inventory as a new edit.

The [Workshop patch](../tools/workshop-dimstorage.py) keeps the last confirmed contents for remote chests. They pick up changes from the shared inventory when they tick. In the same dimension it checks the chest identity, frequency and slot contents before recording a successful write.

A first test patch fixed single withdrawals but still let two players take the same eight items at once. The revised patch checks clicks against the shared inventory. If the chest is behind, the click is refused. Wait for the contents to refresh before trying again.

## Two players on the repaired build

We ran the [repair tool](../tools/repair-workshop.py) on a stopped test installation. The launcher compiled the revised native projects and verified 35 libraries. A second run recognized the repaired profile. The dedicated server and both local clients used `native-0342a42-536d94e902f9`. Match the [source hash](../pack/workshop-dimstorage.json) when checking your build. The mod's version label still reads 0.2.37.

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

## Limits and repeat checks

This test used one public frequency, loaded chunks, a single XNet input and one hopper. Keep one automatic extractor per shared channel. Multiple extractors in different dimensions, drag operations, tablets, tanks, chunk unloading and internet latency remain unverified. The two server logs recorded 62 and 61 warnings, including skipped world generation data. Neither logged an error.

[Recorded inputs, commands and saved slots](../tests/workshop-dimensional.json) · [Closed-save checker](../integrations/automation/check_dimensional.py)

The checker is for the recorded test layout and guest names. It reads the Overworld and Nether chunks, the shared inventory file and both guest saves. Stop the server first. Run the following from the project directory with the path to the test world.

```powershell
python integrations/automation/check_dimensional.py PATH_TO_TEST_WORLD
```
