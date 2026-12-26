# GearBox WAILA multiplayer replies

[Player guide](../../docs/outlands-multiplayer.md#block-details-after-a-disconnect) · [Build pin](../../pack/waila-replies.json) · [Network changes](net.patch) · [Server hooks](lib.patch)

[GearBox WAILA 0.1.2](https://github.com/GearBox-MC/waila) is © 2026 HerculeWu. Horizon Infinity modified the request handling in 2026. The adaptation and distribution patch are under [CC BY-NC-SA 4.0](LICENSE). The noncommercial and share-alike terms apply. The archive retains the original credits and license. This is an independent pack build with the original `gearbox_waila` ID.

## What changed

A request can arrive as a guest disconnects. The network callback now saves only the player reference and latest request. A server player tick takes the request for that exact player and calls the original responder. It checks the current world, distance, permissions, rate and container lock before sending. The queue lock is released before accessing the host.

Each UUID gets one slot. A newer target replaces the old one. At 256 slots, new players' requests are dropped until space is available. Requests expire after four server tick callbacks. Login, logout, respawn and dimension changes discard pending work for that UUID. Server shutdown clears the queue. The panel may take an extra tick to refresh.

## Reproduce

Run these from the repository root after caching the locked registry packages. The verifier checks the input archive, distribution patch, assembled archive, source and WASM digests. A Rust compiler enables the isolated queue tests.

```powershell
python tools/waila-replies.py
python -m unittest discover -s tests -p "test_waila_replies.py"
```

For a new build, extract the verified archive with its source and Cargo lockfile into an empty development directory. Use the pinned Horizon SDK and Rust 1.99.1 with `cargo horizon-mod build --wasm`. Verify and retest any newly compiled archive before updating the pin.

For the live check, start a disposable Windows loopback server and two separate local clients with control sockets and fresh stderr logs. Only the two test players should be online. Leave one looking at a chest with one emerald stack and the other at an unlocked barrel with one diamond stack. Their position and aim should persist across logins. The following command disconnects and reconnects both clients repeatedly. Substitute your paths and guest names.

```powershell
python tools/test-waila-reconnect.py GAME_DIR SERVER_DIR --chest West West.sock West.log --barrel East East.sock East.log --rounds 30
```

Each round checks that both players left and returned, the server stayed healthy and each guest received the expected item type. Check quantities and lock messages separately in the HUD. Use `--stock-waila` on both sides only in a separate test setup to compare the registry build.
