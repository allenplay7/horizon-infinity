"""Match the compressor used to pin the reviewed Infinity archives."""

from contextlib import contextmanager
import zipfile
import zlib


@contextmanager
def locked_compression():
    """Reproduce the original Windows zlib-ng streams in this single-process builder."""
    # Plain zlib and zlib-ng can encode identical members differently. Python's
    # ZipFile has no public per-archive compressor argument. Scope the adapter to
    # the rebuild and leave all other ZIP operations on the interpreter default.
    if hasattr(zlib, "ZLIBNG_VERSION"):
        yield
        return
    try:
        from zlib_ng import zlib_ng
    except ImportError as error:
        raise ValueError("Pinned archive builds require zlib-ng. On CPython 3.12 x64 install "
                         "tools/requirements-max-build.txt in the build environment.") from error
    original = zipfile.zlib
    try:
        zipfile.zlib = zlib_ng
        yield
    finally:
        zipfile.zlib = original
