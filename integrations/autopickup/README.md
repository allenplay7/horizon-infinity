# Block XP in AutoPickup

The [Workshop ore tests](../veinminer/README.md#diamond-ore-and-experience) cover this server-side trial with the paired Vein Miner change. The installer still uses AutoPickup 1.4.21.

The original listener puts experience in a player's queue before Horizon checks the block drops rule. With the rule off and both pickup options on, a single deepslate diamond ore awarded six XP and no diamonds. With those settings off it gave nothing.

The [patch](block-xp.patch) leaves experience in the block drop event. Horizon can clear it before spawning an orb. AutoPickup already handles emitted orbs in `orb_joins`, where it checks the owner and the player's Block XP preference. This preserves the existing delayed award and leaves the item handler alone. The SDK pin moves to the same build as Workshop.

## Build from source

Use a clean checkout of [Lukarbonite/AutoPickup at 9d61cc9](https://github.com/Lukarbonite/AutoPickup/tree/9d61cc9145d2ec675a8d52500f702b72b4e0aec1/horizon) with LF endings. The release tag for the Java mod lacks the Horizon folder. From the repository root with Horizon SDK 0342a42 and the Rust 1.99.1 toolchain available, run

```powershell
git -c core.autocrlf=false apply --directory=horizon PATH_TO/block-xp.patch
Set-Location horizon
cargo test --locked --lib --offline
cargo horizon-mod build --wasm
cargo horizon-mod check target/horizon-mod/autopickup.hmod
```

Use a separate test profile. Existing XP in a save is unaffected by this change. No compiled AutoPickup package is distributed here.

AutoPickup by Lukarbonite. Horizon Infinity changed block XP handling, the build pin and version metadata on 28 December 2026. The [AGPL-3.0-only license](LICENSE) applies to this patch.
