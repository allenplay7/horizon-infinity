# Local Workshop texture compatibility

The two reported symptoms have separate causes on Horizon Nightly `0342a42`.

## Dedicated atlas messages

Farmer’s Delight and Expanded Delight each contribute a block and item atlas, while Things and Tom’s Storage contribute one block atlas each. Their native sources register the four custom `:layers` types and use the player’s Minecraft resources to compose the textures. All 56 staged layer inputs match their declared PNG CRCs.

Horizon registers native resource sources only for the client role. Dedicated startup still parses and merges the atlas stack, so it logs six skipped layers. A higher-priority resource pack cannot silence the messages because Horizon parses each lower layer before merging. The recorded guest logs contain no corresponding atlas errors. A focused upstream change belongs in dedicated asset preparation, where the renderer-only custom layers can be excluded without changing validation on clients. [Role guard](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-client/src/game/modding/mods/mod.rs#L579) · [Atlas merge](https://github.com/horizon-rust/horizon/blob/0342a42bd8279d6d5ba4b06ef6f3271b797f5667/crates/horizon-client-render/src/packs.rs#L1795)

## Elevator textures on ChunkMap

Both guest logs reported that ChunkMap drew `elevatorid:elevator_black` grey. The block’s model and PNG are present. ChunkMap 0.3.0’s PNG reader rejects Adam7 interlacing, which is used by seven block textures in the pinned ElevatorID archive. This affects its minimap colour lookup. The warning alone does not indicate a missing game-renderer texture.

The following command makes a local resource pack containing non-interlaced encodings of those seven PNGs. It verifies the input against the [Workshop lock](../../pack/workshop.json) and preserves RGB samples, colour metadata and the original notices.

```powershell
python -B integrations/textures/build-elevator-textures.py .cache/elevatorid.hmod --output PATH_TO_SCRATCH/elevator-chunkmap.zip
```

The `stage-combined.py --outlands` option prepares and enables this ZIP automatically. For manual setup, put the resulting ZIP in each test guest’s `resourcepacks` directory and enable it in **Options → Resource Packs**. Place it above other packs that override those seven textures only when you want to use the locked ElevatorID colours. Keep the original ElevatorID package installed and leave the dedicated server unchanged.

Three offline checks passed. An independent image decoder produced identical RGB samples for every original and replacement. In the [Workshop with Outlands trial](../../tests/workshop-outlands.json), the black elevator remained under the guest at login. The previous missing-texture warning disappeared. ChunkMap reported 60 block colours with zero missing on rejoin. The dedicated atlas messages persisted.
