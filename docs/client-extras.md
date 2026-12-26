# Outlands extras

[Installation](setup.md#add-the-tested-extras) · [Mod checks](outlands-checks.md) · [Known issues](limitations.md)

The regular Outlands installer includes **Small Structures** and **three client extras** by default. To opt out use `--no-small-structures` on both sides or `--no-client-extras` on the client. Small Structures adds camps and ruins beyond the ATM10 list. The three extras target Minecraft 26.3 and were tested here on Horizon 26.4.1 nightly `0342a42`. Keep them off the server.

![A guest at the meadow camp with the minimap and FPS counter in opposite corners](images/outlands-camp.png)

## What worked

| Option | Result | Still open |
| --- | --- | --- |
| Small Structures 0.8 | Both the solo player and a local guest saw an unlit campfire in the snow and a lit one in the meadow. | [Two hot camps](outlands-hud.md#hot-camp) generated more than 3,000 blocks away. Other variants remain open. |
| FPS Overlay 3.0.4 | The [current layout](outlands-hud.md) showed the counter at bottom left at 960 × 600 and 1280 × 720. | Other window sizes and HUD layouts. |
| Particle Rain 0.1.0 | The mod reported 581 rain particles and 232 splashes in the meadow, then 1,503 snow particles at the snowy camp. | Cost on lower-end hardware. |
| Smooth Swapping 1.0.0 | Three apples moved from the hotbar into inventory and back intact. [Before](images/outlands-swap-before.png) / [Moving](images/outlands-swap-moving.png) / [After](images/outlands-swap-after.png) | Other speeds, container types and curves. |

Fresh installs use the bottom-left FPS position. Adding FPS to a previous top-left map setup retains the original bottom-right placement. Existing preferences take priority. The top right can hide the counter beneath tutorial messages.

## Check weather in game

Type `/particlerain debug` in chat. At the meadow camp, the mod reported zero particles under clear skies and 813 in rain. At the snowy camp the count briefly exceeded the displayed target of 1,500. After clearing the weather we saw 505 lingering snow particles and then zero. These are individual readings from the mod on a solo client with stock JEI.

## Combined test

A disposable solo world used seed `4242` with all nine ZIPs. We restarted with the three extras, then joined a dedicated server twice, restarting both processes in between. The guest had 62 registry packages and the three extras. The host had 50 registry packages. Both had the registration companion. The server and guest agreed on the Miner output after extraction.

- The campfires were at `-461 72 547` and `93 118 578`. The guest saw the lit campfire again after restarting.
- The guest saw the Warship chest at `-651 69 -612` and eight barrels in the sampled area.
- The Nether room had a trial spawner and four nearby vaults, two normal and two ominous. The guest rejoined in that room with the spawner and an ominous vault still present.

All nine ZIP hashes matched between both installers and the tested world. The solo reopen and both multiplayer starts loaded 31 WASM modules without a recorded hook trap. The initial run without the three client extras hit the known stock JEI timeout. Two further guest starts used the [native viewer](outlands-viewer.md) with the same nine ZIPs and three extras. [Building and storage checks](outlands-checks.md#building-and-storage-test) covered a second full restart. These checks used commands and supplied materials. A [two-guest test](outlands-multiplayer.md) also covered shared storage, claims, combat and short performance samples. Long sessions remain open.

## Change only the client extras

Stop the client. From the project folder, check the proposed changes before installing into an existing stock profile.

```powershell
python tools/stage-client-extras.py PATH_TO_PROFILE --check
python tools/stage-client-extras.py PATH_TO_PROFILE
```

To remove unchanged extras tracked by the installer, run `python tools/stage-client-extras.py PATH_TO_PROFILE --remove`. Keep world ZIPs in place. Use a new world for a different structure selection.

[Client pins](../pack/client-extras.json) · [World pin](../pack/supplements.json) · [Test record](../tests/outlands-extras.json)
