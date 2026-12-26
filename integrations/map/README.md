# Chunk Map folder scan

[Player guide and measurements](../../docs/map-recovery.md) · [Pinned build](../../pack/map-scan.json) · [Review the changes](client.patch)

[Chunk Map 0.3.0](https://github.com/GearBox-MC/chunkmap) is © 2026 HerculeWu. Horizon Infinity adapted the map discovery code in 2026. This adaptation and the distribution patch are under [CC BY-NC-SA 4.0](LICENSE). The archive retains its upstream credits, license and third-party notices. Use is subject to the noncommercial and share-alike terms. The package ID remains `chunkmap`.

The original client recursively listed the entire map directory in one tick. The patch queues the next folder and cursor, reads one page of at most 16 entries per eligible tick and defers loose-file migration until the scan ends. The ordinary journal and save path can still run. A missing directory ends that branch. Other listing errors are retried twice, then logged and counted as an incomplete scan. The host still enumerates a directory in one call and a very large directory can still be slow. The entry count is a running estimate if the directory changes during the scan.

## Verify locally

The installer verifies the stock registry archive, reconstructs the tested WASM archive from `chunkmap.delta` and checks its digest, SDK, usage record, source, notices and unmodified files. The delta borrows the original assets. It cannot install by itself.

```powershell
python tools/map-scan.py
python -m unittest discover -s tests -p test_map_scan_regression.py
```

Run these checks from the repository with the stock pack and SDK in the build cache. The tests compare the full source against the [review diff](client.patch) and confirm [scan.rs](scan.rs) is in the shipped client. When Rust is available, [test_scan.rs](test_scan.rs) runs that same function against a simulated file service with 65 loose regions, an absent folder, empty and nonempty legacy files, and transient and persistent listing failures. The test stops if a tick lists more than one page or if retries fail to end.

## Inspect or rebuild

Extract the verified archive to a new development directory. It contains the modified source, Cargo manifest and lockfile. Use the Horizon mod tool with the pinned SDK and Rust 1.99.1, then run `cargo horizon-mod build --wasm`. A new build needs its own verification before inclusion. Keep your active game profiles separate.
