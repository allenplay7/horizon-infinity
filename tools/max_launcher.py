"""Interactive Windows entry point for a fresh or existing Max 119 instance."""
import os
from pathlib import Path
import runpy
import subprocess
import sys


HERE = Path(__file__).resolve().parent
CLI = runpy.run_path(str(HERE / "install.py"))
MAX = runpy.run_path(str(HERE / "install-workshop.py"))


def run(executable, ask=input):
    print("Horizon Infinity Max 119 for Horizon Launcher")
    print("Close the game and launcher first. Use Minecraft 26.4.1 and prepared Nightly 0342a42.")
    print("This keeps your Modpacks edition and its worlds separate.")
    action = ask("[I] Install or resume    [C] Check    [P] Check and play    [Q] Quit> ").strip().lower()
    if action in ("", "q"):
        return
    if action not in ("i", "c", "p"):
        raise ValueError("Choose I, C, P or Q.")
    if action == "i":
        print("Review the 33 native projects in docs/workshop-coverage.md before continuing.")
        print("Native code runs with your Windows account permissions. Horizon remembers trust.")
        if ask("Type TRUST to install these projects, or press Enter to cancel> ").strip() != "TRUST":
            print("Installation cancelled.")
            return
        flags = ["--max", "--trust-native-code"]
    else:
        flags = ["--check-max"]
    args = CLI["parse_args"](flags)
    native = MAX["NATIVE"]
    versions = native["launcher_data_folder"]().resolve() / "versions"
    print("Checking launcher files, 119 mods and world packs. This can take several minutes.", flush=True)
    instance = MAX["install"](native["Launcher"](executable), versions, args)
    print("Verified Max 119 with 104 server packages and 14 world packs per side.")
    if action == "c":
        return
    if action == "i" and ask("Launch InfinityHarvest now? [y/N] ").strip().lower() != "y":
        return
    subprocess.run([str(executable), "play", "--instance", instance["id"],
                    "--version", instance["version"], "--world", "InfinityHarvest"], check=True)


if __name__ == "__main__":
    try:
        run(Path(os.environ["LOCALAPPDATA"]) / "Programs/Horizon Launcher/horizon-launcher.exe")
    except (KeyboardInterrupt, EOFError):
        sys.exit("Cancelled.")
    except CLI["NATIVE_ERRORS"] as error:
        sys.exit(str(error))
