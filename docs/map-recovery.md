# If Chunk Map disconnects you when reopening a world

[Setup](setup.md) · [World checks](world-checks.md) · [Other issues](limitations.md)

This procedure is for **Chunk Map 0.3.0** on the pinned Outlands build. Use it only when a previously explored world fails to reopen and the log shows Chunk Map stopping at the 100 ms hook limit. For a missing recipe list, use the [JEI guide](outlands-viewer.md).

## Check first

1. Close Horizon. Keep the world, registration companion and ZIPs in place.
2. Find the client profile containing `horizon-mod-data`. In the failing log, find `chunkmap: map data folder worlds/` and copy the final folder name. The example below uses `sp_InfinityOutlandsPlus`. Use your exact key.
3. Run these read-only checks from the project folder. Replace both paths and the key.

```powershell
python tools/check-session.py "PATH_TO_LOG" --contains chunkmap
python tools/compact-chunkmap.py "PATH_TO_PROFILE" sp_InfinityOutlandsPlus
```

Look for a Chunk Map timeout, sometimes followed by a failed payload and a disconnect. A client can also reach the world with a disabled map. If the second command reports zero segments, or stops with an error, leave the files alone. This procedure only handles pending map data.

### If there are zero pending segments

Leave the map files in place. Close other Horizon sessions, start this profile by itself and check the new log. In a multiplayer stress run with another world loading, the client stopped while reading map data, then disconnected when a tile arrived. The offline check found zero pending segments. That case does not call for journal compaction. After the other world closed, the same guest rejoined the running server, loaded all 5,588 recipes and kept all 261 XP.

## Finish saving the map

With Horizon **still closed**, use the same profile and key. Leave the tool running until it finishes. It moves the original journals and any map files it replaces into a new backup directory in the profile. It leaves the world save, waypoints and claims alone.

```powershell
python tools/compact-chunkmap.py "PATH_TO_PROFILE" sp_InfinityOutlandsPlus --apply --stopped
```

Keep the printed backup location. Start the same world, press **M** and check the explored area and waypoints. Stop the game normally and repeat the read-only checks. If the operation was interrupted or the problem returns, keep the original files and new map data separate. A process kill or power loss can bypass error rollback. Do not copy an old journal onto newer exploration.

The offline tool follows the mod's CMJ1 journal order and uses the original CMR3 tile bytes. It skips entries already covered by newer containers. It stops if an update would drop explored tiles or if it encounters unsupported data. Only the three built-in dimensions are supported. New exploration can create another large journal. Horizon's hook limit still applies.

## What happened in testing

After visiting structures in all three dimensions, the client had seven pending segments, about 2.4 MB. One reopen disconnected and a retry lost the map. The recovered data contained **154 pending regions in 59 map containers**. Every pending region matched its original bytes immediately after recovery. Two subsequent launches joined with the map working. A new [End Gate waypoint](images/outlands-waypoint.png) survived a restart. Both exits reported zero regions left in the journal. The engine still logged a dropped leave notification on exit. Stock JEI timed out independently on the second launch.

This is a recovery option for the observed failure. The exact instruction that exceeded the hook budget is unknown. The installer does not run recovery automatically.

<details>
<summary>Diagnostic option for maintainers</summary>

`tools/park-chunkmap.py PROFILE MAP_KEY` inspects the active and parked journals. With `--park --stopped`, it moves only the pending segments aside. Unflushed areas may disappear. Use `--restore --stopped` only to undo parking before playing again. It refuses to mix two journals. This command cannot undo compaction. Compaction retains a separate directory of originals.

</details>
