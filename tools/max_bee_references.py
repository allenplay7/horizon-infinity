"""Reproduce or check the isolated Apiary World Registrations archive."""
import argparse
from pathlib import Path

import max_references as refs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="Rebuild the private Apiary archive from external files")
    build.add_argument("--baseline", required=True, type=Path, help="Exact Orchard 0.1.6 HMOD")
    build.add_argument("--inputs", required=True, type=Path, help="Directory with six approved external inputs")
    build.add_argument("--output", required=True, type=Path, help="New archive path")
    verify = commands.add_parser("verify", help="Check the installed Apiary archive and original providers")
    verify.add_argument("--home", required=True, type=Path, help="Installed pack home with original JARs")
    verify.add_argument("--native-home", type=Path, help="Optional separate directory for original native donors")
    args = parser.parse_args()
    if args.command == "build":
        payload = refs.build_apiary(args.baseline.read_bytes(), args.inputs)
        with args.output.open("xb") as target:
            target.write(payload)
    else:
        refs.verify(args.home, {"sha256": refs.APIARY_PROVIDER, "version": refs.APIARY_VERSION},
                    native_home=args.native_home)
    print(f"Verified Apiary World Registrations {refs.APIARY_VERSION} SHA-256 {refs.APIARY_PROVIDER}")


if __name__ == "__main__":
    main()
