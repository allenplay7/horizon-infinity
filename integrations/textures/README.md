# Local Workshop texture compatibility

The original Workshop fixes target Horizon Nightly `0342a42`. The client needs the resource packs. A dedicated server can keep its original files.

## Max 119.8.35 on a397cae

To reproduce the [XNet inventory models](../../registry/max-xnet-items-trial.json), run `python integrations/textures/build-xnet-models.py --items --output infinity-xnet.zip` in the source checkout with a new output path. Omitting `--items` preserves the exact earlier pack.

The extended resource pack adds an item definition and a model for each of four cables, four ordinary connectors, five advanced connectors, two routers and a facade. Magenta marks the routing channel. Advanced connectors have a gold band. The blue cable and ordinary blue connector still use XNet’s own models. All 21 existing entries, including the five blockstates and the filter, remain unchanged. See [fresh and existing profile results](../../registry/max-tab.md#max-119835-in-the-private-catalog).

## Infinity items

![The five item sprites](infinity-items.png)

The [RC3 client pack](../../docs/rc3.md) maps each of the five pack-defined items to its own generated item model and 32×32 RGBA sprite. To reproduce the ZIP and digest from the [original sprites](infinity-items/), run `python integrations/textures/build-infinity-items.py`. Add `--check` for a read-only verification.

The Windows Workshop check used a new Creative world, 86 packaged mods, 33 native projects and 13 world ZIPs. All five appeared together in the hotbar. The Core also appeared in hand. The Core, Relay and Beacon Core advancement notifications used the new artwork. The stopped player save held exactly one of each item. The test used commands and did not exercise the recipes.

## XNet antenna and redstone proxies

The five original XNet 0.2.51 block definitions reference connection properties that these blocks lack. The current Workshop installer with `--outlands` generates `infinity-xnet.zip` alongside the ElevatorID texture fix. Its models use existing XNet and Minecraft textures. They replace the visuals for the antenna base, mast, dish and two redstone proxies. Network logic, recipes and collision boxes are unchanged. Five exact filters in `pack.mcmeta` remove the lower-priority blockstates before the renderer binds their invalid properties. All 20 asset files are identical to the original pack. Fresh builds store these small files without compression for a consistent ZIP hash across platforms. All 21 entries, including the metadata, match the contents of the compressed Windows trial. The [placement test](../../docs/workshop-checks.md#cinnamon-saplings-and-xnet-blocks) found zero XNet property warnings after restart. [Reviewed resource hashes](../../pack/workshop-xnet-models.json)

![XNet blocks and the adjacent Storage Delight drawer](../../docs/images/workshop-xnet.png)

A Windows test placed all five blocks in the 115-package Workshop profile with 13 world ZIPs. After reopening the same world, the new models appeared in the world, hotbar and antenna tooltip. The adjacent Storage Delight oak drawer preserved seven iron ingots. The command registration warning remained, although `/storagedelight client` returned a catalog count of 169 in solo play. This test used commands. It did not check signal routing or wireless range.

For a full Workshop profile with a stage receipt, keep its original ZIP in place. Replacing the ZIP manually would invalidate the receipt. Fresh full installs include the revised pack. For a standalone client without a managed pack, close the game, run this from the repository root and enable the new ZIP in Resource Packs. Keep the existing ElevatorID pack enabled.

```powershell
python integrations/textures/build-xnet-models.py --output PATH_TO_CLIENT/resourcepacks/infinity-xnet.zip
```

The generator refuses to replace an existing ZIP. If you already use a custom XNet resource pack, choose which visuals should have priority.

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
