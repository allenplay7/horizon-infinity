# Workshop command routing

[Build the XNet smelter](../../docs/workshop-smelter.md) or [inspect the two-batch test](../../tests/workshop-smelter.json). The [save checker](check_smelter.py) checks the dedicated test layout after closing the game.

In the [two-player trial](../../tests/native-viewer.json), `/gateways list`, `/mininggadgets info` and `/mininggadgets energy 1000` all returned DimStorage usage. The DimStorage handler cancelled the command even when its first word belonged to another mod.

The [native viewer setup](../../docs/combined.md) now checks the original [DimStorage 0.2.37](https://github.com/AdLf0208/dimstorage) source against the [Harvest lock](../../pack/harvest.json). In the unpublished local staging directory, [route-commands.py](route-commands.py) inserts one check in `src/support.rs`. Commands beginning with `dimstorage` or `dimtablet` keep their original handling. Other commands continue to the next handler.

The original release archive and its license notices stay intact. The [integration lock](../../pack/foundry-jei.json) records the original and resulting source hashes. A different source, missing anchor or mismatched build stops verification. The original DimStorage project is AGPL-3.0-only. Keep the local source and notices with the test build and review the license before offering it to others.

The standard registry release and earlier native comparisons do not include this change.

## Live checks

The [post-fix trial](../../tests/workshop-routing.json) verified that the server answered `gateways list` with six entries. Both `dimstorage list` and `dimtablet list` returned their original ten-item list. Run `/mininggadgets info` directly from the player holding the gadget. A console command using `execute as` still reported that no gadget was held. The guest command returned the charge. The mining check used a test operator to supply 1,000 FE, removed the role before mining, then checked the stone block and the charge on the server.
