"""Keep the client and dedicated world selections in sync."""


from pathlib import Path


def add_options(parser, *, client):
    world = parser.add_mutually_exclusive_group()
    world.add_argument("--bare", action="store_true", help="Install Outlands without world packs")
    world.add_argument("--world-packs", action="store_true", help="Install six ZIPs without ATM structures")
    parser.add_argument("--atm-structures", type=Path, metavar="HELLISHTRIALS_JAR",
                        help="Use the pinned local Nether Trials JAR in place of its download")
    toggle(parser, "small-structures", "Small Structures on both client and host")
    if client:
        toggle(parser, "client-extras", "FPS Overlay, Particle Rain and Smooth Swapping on the client")


def toggle(parser, flag, label):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--" + flag, action="store_true", default=None, help="Include " + label + " (default)")
    group.add_argument("--no-" + flag, action="store_false", dest=flag.replace("-", "_"), default=None,
                       help="Skip " + label)


def resolve(parser, args):
    if not args.outlands and (args.bare or args.world_packs or args.atm_structures):
        parser.error("--bare, --world-packs and --atm-structures require --outlands")
    if args.bare and args.atm_structures:
        parser.error("--bare cannot be combined with --atm-structures")
    full = args.outlands and not args.bare and (not args.world_packs or args.atm_structures is not None)
    for name in ("small_structures", "client_extras"):
        if hasattr(args, name):
            choice = getattr(args, name)
            if choice is not None and not full:
                parser.error(f"The {name.replace('_', ' ')} option requires the full --outlands setup")
            setattr(args, name, full if choice is None else choice)
    return args
