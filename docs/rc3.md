# Horizon Infinity 0.1.0-rc.3

[Download the full installer](https://github.com/allenplay7/horizon-infinity/releases/download/v0.1.0-rc.3/Horizon-Infinity-0.1.0-rc.3.zip) · [Windows setup](setup.md) · [Release files and checksums](https://github.com/allenplay7/horizon-infinity/releases/tag/v0.1.0-rc.3)

This Windows prerelease packages the full Outlands and Workshop installers for Minecraft 26.4.1 and Horizon nightly `0342a42`. Extract the ZIP and follow the setup guide. The installer downloads pinned dependencies. Workshop needs a trusted native build. The smaller 54-mod Horizon registry edition remains [Outlands RC2](../registry/README.md).

## Five new item textures

![From left to right, the Infinity Core, Resonance Relay, silver ingot, refined glowstone ingot and Frontier Beacon Core](../integrations/textures/infinity-items.png)

Full Outlands includes the Core and Relay. Workshop includes all five. Fresh installs enable the pack on the client. Existing Infinity Nexus artwork stays in place. The item IDs, recipes and server files are unchanged.

For an existing profile, close the game. From the extracted installer folder, replace the example path with the client folder containing `horizon-mods` and run

```powershell
python tools/infinity-icons.py "C:\Horizon\MyClient"
```

Add `--remove` to undo the change. You can also put the [item pack ZIP](../dist/infinity-items-0.1.0-rc.3.zip) in the client’s `resourcepacks` folder and enable it in Resource Packs. A higher priority custom pack can override these textures.

## Fixes and progression

- **Outlands** includes the [recipe viewer update](outlands-viewer.md), [map recovery](map-recovery.md), [AE2 pickaxe and Miner drop fixes](outlands-drops.md) and [multiplayer block information fixes](outlands-multiplayer.md#block-details-after-a-disconnect).
- **Workshop** includes the [shared CPU and terminal fixes](workshop-terminal.md), [DimStorage repairs](workshop-dimensional.md), [silver recipes](workshop-silver.md) and [salt processing](workshop-salt.md). Use the [Workshop repair instructions](workshop-terminal.md#update-workshop) for an existing installation. Enable the [safe quarry option](workshop-full.md#prevent-duplicate-quarry-drops) before using the Builder.
- **Multiplayer mining** has an [optional three-mod trial](workshop-mining.md) for testers with the exact reviewed local builds. AutoPickup .4 kept furnace XP with the guest in the tested cases, including when standing on a slab. Restore an existing .2 trial before switching. The experimental binaries are excluded from this release.
- **Progression** includes the [Infinity Core and its AE2 crafting route](outlands-core.md). The assisted campaign completed all 15 rewards and returned with [five looted echo shards](outlands.md#finding-the-rare-ingredients). This leaves unassisted balance and full multiplayer acquisition open.

Keep each save with its original profile. Match host and guest mod versions. Close crafting screens before leaving a shared world. Loose items can reach another player or a hopper.
