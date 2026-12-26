"""Limit DimStorage 0.2.37 to its two registered roots in a local Workshop build."""
import hashlib
from pathlib import Path
import tempfile

ORIGINAL = "3cde6663b921e829ddc6611e04d36ba16b2436149c0eb9bfe7b1c3874abcec6f"
ANCHOR = b"    let invocation = event.command;\n"
GUARD = b"""    // Horizon Infinity local integration. Pass other mods' commands to their owners.
    if !matches!(
        invocation.literals.first().map(String::as_str),
        Some("dimstorage" | "dimtablet")
    ) {
        return Flow::Continue;
    }
"""


def transform(source):
    if hashlib.sha256(source).hexdigest() != ORIGINAL or source.count(ANCHOR) != 1:
        raise ValueError("Expected the exact DimStorage 0.2.37 command handler")
    return source.replace(ANCHOR, ANCHOR + GUARD)


def apply_local(directory):
    handler = directory / "src/support.rs"
    if handler.resolve() != handler.absolute() or not handler.is_file():
        raise ValueError("Expected a local command handler")
    source = handler.read_bytes()
    updated = transform(source)
    with tempfile.TemporaryDirectory(dir=directory.parent) as scratch:
        pending = Path(scratch) / "support.rs"
        pending.write_bytes(updated)
        if handler.read_bytes() != source:
            raise ValueError("DimStorage changed while preparing the command guard")
        pending.replace(handler)
