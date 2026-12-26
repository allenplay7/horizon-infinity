# Optional client extras

These three client mods were tested as a group with the original eight-ZIP Outlands world. They are separate from the default installer and the dedicated server. All three packages declare game version 26.3. Their pinned archives passed the compatibility checks on nightly `0342a42` for 26.4.1.

| Package | Observation |
| --- | --- |
| FPS Overlay 3.0.4 | The counter was visible. The original top-left setting can cover the revised minimap. |
| Particle Rain 0.1.0 | Snow appeared during precipitation. The test did not isolate the mod from the base weather renderer. |
| Smooth Swapping 1.0.0 | Three golden apples transferred to the inventory and back. Animation timing was not measured. |

The guest count rose from 28 to 31 WASM packages. One run showed JEI and a later run hit its timeout. This also happened without these extras. Extended performance and multiplayer behavior remain untested.

To reproduce in a stopped test profile, run the commands separately from the repository root. The first checks the proposed additions. The last removes only unchanged archives installed by this tool.

```powershell
python tools/stage-client-extras.py PATH_TO_PROFILE --check
python tools/stage-client-extras.py PATH_TO_PROFILE
python tools/stage-client-extras.py PATH_TO_PROFILE --remove
```

[Archive pins and settings](../pack/client-extras.json)
