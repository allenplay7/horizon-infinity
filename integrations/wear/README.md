# Durability Viewer

[Player guide](../../docs/outlands-hud.md#tool-wear-and-repair) · [Pinned hashes](../../pack/tool-wear.json) · [Source changes](wear.patch) · [MIT license](LICENSE)

The [original Horizon client mod](https://github.com/GoldenRose01/DurabilityViewer/tree/horizon-port/horizon) reads player inventory slots that are available only on the server. The updated client reads equipped stacks from `ClientHost::local_equipment`. It checks both hands and four armor slots, ignoring items with no durability. It reads no other inventory and sends no network messages.

Full clients already use Inventory HUD Next for routine counts and Chunk Map in the lower right. The updated viewer reserves two rows beneath the compass and Totem Counter for damaged equipment with ten uses or fewer. The warning disappears when the player switches to a healthy item or takes off the damaged armor.

## Read the comparison

The [two-client record](../../tests/tool-wear.json) lists the stock client first. The server observations track the pickaxe in slot 0 and cobblestone in slot 1. We equipped fresh test items between the threshold and break checks. The display samples count matching pixels in the first warning label at x 52–87, y 112–125 on a 960 × 600 client. Yellow has red and green at least 250 with blue below 100. Red has red at least 250 with green and blue below 100. We checked the item icons visually. The `custom` sample has the Inventory HUD Next equipment panel hidden.

## Verify the archive

From the project root, run `python tools/verify-workshop.py`. With the pinned registry archive in the cache, `python tools/tool-wear.py` checks only this integration. Both paths validate the original, patch and reconstructed archive. The client keeps the registry filename. A server needs no extra mod.

## Rebuild from source

Extract the [registry archive](https://github.com/horizon-rust/horizon-mods/releases/tag/durabilityviewer-1.13.1) into a clean folder. Omit `mod.wasm` and `uses.json`. In that folder apply the patch with the installed Horizon tools for SDK `0342a42` and Rust 1.99.1.

```powershell
git -c core.autocrlf=false apply --whitespace=nowarn PATH_TO/wear.patch
cargo horizon-mod build --wasm
```

The package includes the updated source, attribution and [upstream license](https://github.com/GoldenRose01/DurabilityViewer/blob/horizon-port/LICENSE). The original authors are Giselbaer and fanta. The changes use the same MIT license.
