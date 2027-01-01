"""Read-only installation and native build checks for the Max test releases.

Horizon still checks account access, game preparation and current trust at launch.
"""
import argparse
import json
from pathlib import Path
import re
import runpy
from zipfile import BadZipFile


HERE = Path(__file__).resolve().parent
UPGRADE = runpy.run_path(str(HERE / "max_upgrade.py"))
TRIAL = runpy.run_path(str(HERE / "max_registry_trial.py"))
REGISTERED = UPGRADE["REGISTERED"]
TAB = UPGRADE["TAB"]
DIRECTORY = UPGRADE["NATIVE"]["NATIVE"]["directory"]
REGULAR = UPGRADE["NATIVE"]["regular"]
TARGETS = UPGRADE["REVIEW_TARGETS"]
IMPORT_HINTS = {
    "panels": "Open the Max test shortcut.",
    "inscriber": "Open the isolated launcher with the private Inscriber test catalog.",
    "zoom": "Open the isolated launcher with the private Zoom test catalog.",
    "jade": "Open the isolated launcher with the private Jade test catalog.",
    "quest-atlas": "Open the isolated launcher with the private Quest Atlas test catalog.",
    "drawers": "Open the isolated launcher with the private drawer test catalog.",
    "atlas-resources": "Open the isolated launcher with the private Atlas resource catalog.",
    "atlas-drops": "Open the isolated launcher with the private Atlas block drops catalog.",
    "atlas-storage": "Open the isolated launcher with the private Atlas storage catalog.",
    "atlas-terminal": "Open the isolated launcher with the private Atlas terminal catalog.",
    "atlas-trail": "Open the isolated launcher with the private Atlas Trail catalog.",
    "ae2-fuel": "Open the isolated launcher with the private AE2 fuel catalog.",
    "xnet-items": "Open the isolated launcher with the private XNet items catalog.",
    "occultism-art": "Open the isolated launcher with the private Occultism art catalog.",
    "atlas-ritual": "Open the isolated launcher with the private Atlas Ritual catalog.",
    "atlas-crusher": "Open the isolated launcher with the private Foliot Crusher catalog.",
    "atlas-coop": "Open the isolated launcher with the private co-op ritual catalog.",
}
VERSION = TRIAL["TRIAL"]["panels"]["version"]
PACK = TAB["PACK_ID"]
NIGHTLY = TAB["metadata"]("apiary")["base"]
NATIVE_TAG = re.compile("native-" + TAB["metadata"]("apiary")["sdk"][:7] + "-[0-9a-f]{12}")
READ_ERRORS = (OSError, BadZipFile, ValueError, TypeError, KeyError, IndexError, AttributeError, RuntimeError)


def selected_tag(launcher):
    """Read only the per-instance version pin. Never execute or select a launcher."""
    if not (launcher / "instances.json").exists():
        return None
    instances = REGISTERED["read"](launcher / "instances.json")["instances"]
    return instances.get("pack:" + PACK, {}).get("version")


def review_version(launcher):
    """Describe the saved pin without resolving Latest or displaying profile text."""
    location = f"Before Build, open Max > Instance settings > Installation and select {NIGHTLY}."
    try:
        tag = selected_tag(DIRECTORY(launcher.absolute()))
    except READ_ERRORS:
        return dict(kind="unavailable", note=f"Could not read the version pin. {location}")
    if tag is None:
        return dict(kind="latest", note=f"No version pinned. Max follows Latest. {location}")
    if tag == NIGHTLY:
        return dict(kind="nightly", note=f"Max is pinned to {NIGHTLY}.")
    if isinstance(tag, str) and NATIVE_TAG.fullmatch(tag):
        return dict(kind="native", note="Max is pinned to an a397cae native tag. Build verification is separate.")
    return dict(kind="other", note=f"Max has a different version pin. {location}")


def verify_build(home, launcher, tag, target="panels"):
    if not isinstance(tag, str) or not NATIVE_TAG.fullmatch(tag):
        raise ValueError("The instance does not have the reviewed Nightly native build selected")
    pins, meta = UPGRADE["target_lock"](target)
    versions = DIRECTORY(launcher / "versions")
    folder = DIRECTORY(versions / tag)
    REGULAR(folder / ".installed")
    if REGULAR(folder / "horizon-client.exe").stat().st_size == 0:
        raise ValueError("The native client executable is empty")
    REGULAR(DIRECTORY(versions / meta["base"]) / ".installed")
    receipt = REGISTERED["read"](folder / "native-mods.json")
    if target == "panels":
        sources = TAB["native_sources"]("apiary") | TRIAL["TRIAL"]["changed_native_sources"]
    else:
        sources = TAB["native_sources"](target)
    if len(sources) != 33 or sources.keys() != {key for key, pin in pins.items() if pin["kind"] == "native-mod"}:
        raise ValueError("Native source locks differ from the requested pack")
    native = {k: (pins[k]["version"], digest) for k, digest in sources.items()}
    REGISTERED["check_receipt"](receipt, meta, native)
    REGISTERED["check_build"](folder, receipt, native, home)
    return dict(projects=len(native), libraries=len(receipt["libraries"]), left_out=receipt["left_out"])


def verify_inputs(home, target="panels"):
    pins, _ = UPGRADE["target_lock"](target)
    TAB["check_wasm_dependencies"](home, pins)
    refs = runpy.run_path(str(HERE / "max_references.py"))
    checked = refs["verify"](home, pins[refs["PROVIDER"]], store=DIRECTORY(home / "jars"))
    return dict(originals=checked["originals"], definitions=checked["definitions"])


def status(home, launcher, target="panels"):
    version = TAB["metadata"](target)["version"]
    short_version = version.removeprefix("0.1.0-experimental.")
    result = dict(version=version, ready=False, instance=PACK)

    def report(stage, action):
        if stage in ("review", "build"):
            return dict(result, stage=stage, action=action, version_pin=review_version(launcher))
        return dict(result, stage=stage, action=action)

    if not (home.parent / "pack.json").is_file():
        opening = IMPORT_HINTS[target]
        return report("import", f"{opening} In Modpacks, choose Horizon Infinity Max "
                      f"{short_version} and Import as an instance. Wait for the install to finish.")
    try:
        record = REGISTERED["read"](home.parent / "pack.json")
        if record["id"] == PACK and record["version"] != version:
            return report("edition", "This is a different Max release. Keep its saves in place. "
                          f"Use the separate {short_version} test profile.")
        audit = UPGRADE["audit"](home, target)
    except READ_ERRORS:
        return report("files", "Could not verify the Max installation. Check the profile and pack record. "
                      "Use a fresh profile for a new import and keep the old saves.")
    result.update(verified=audit["verified"], expected=audit["expected"], activation=audit["activation"])
    if audit["mismatches"]:
        result["different_files"] = sorted(audit["mismatches"])
        return report("files", "Some mod files differ from this release. Keep your saves and try a fresh import.")
    if not UPGRADE["ready"](audit):
        defaults = audit["defaults"]
        xnet = "resourcepacks/infinity-xnet.zip"
        if target in ("xnet-items", "occultism-art", "atlas-ritual", "atlas-crusher", "atlas-coop") and any(xnet in defaults.get(k, []) for k in ("changed", "missing")):
            return report("resources", f"Max {short_version} needs the updated infinity-xnet.zip for 16 inventory icons. "
                          "Re-import can keep a previous resource pack. "
                          f"Keep the old profile and saves intact. Use a fresh profile for {short_version}.")
        layer = "resourcepacks/infinity-layers.zip"
        if target == "drawers" and any(layer in defaults.get(k, []) for k in ("changed", "missing")):
            return report("resources", "The .27 drawer icons need the matching infinity-layers.zip. "
                          "Re-import can keep the previous file. Keep the old profile and saves intact. "
                          "Import .27 into a fresh profile using the private catalog.")
        return report("resources", "Check the bundled resource packs and their active order in Options.")
    try:
        result["inputs"] = verify_inputs(home, target)
    except READ_ERRORS:
        return report("inputs", "Check the four original downloads, world registrations and linked WASM packages. "
                      "Make sure Modrinth is reachable before a fresh import.")
    switches = result["activation"]
    if switches["content_disabled"]:
        return report("content", "Review the disabled content mods in the Max instance.")
    if switches["native_disabled"]:
        return report("review", "In Max, open Mods. Native mods run with your permissions. "
                      "Review the listed projects individually and enable only those you trust. "
                      "Then review the Build dialog.")
    try:
        launcher = DIRECTORY(launcher.absolute())
        tag = selected_tag(launcher)
        result["build"] = verify_build(home, launcher, tag, target)
    except READ_ERRORS:
        return report("build", "Review the native Build result "
                      "and confirm 33 compiled with none left out. Enabled switches alone are insufficient.")
    try:
        settings = REGISTERED["read"](launcher / "settings.json")
        permission = settings.get("native_mods_allowed_at")
        selected = settings.get("instance")
    except READ_ERRORS:
        return report("launcher", "Could not read the launcher settings. Check that this is the Max test launcher home.")
    if type(permission) is not int or permission < 0:
        return report("review", "The launcher does not record native permission. Open Max in Horizon and review "
                      "the native code decision before Play.")
    if selected != "pack:" + PACK:
        return report("select", "Select Horizon Infinity Max in the launcher sidebar, then check again.")
    result["ready"] = True
    return report("ready", "The install and selected native build match the test release. "
                  "Use a fresh world for play testing.")


def format_status(result):
    lines = [f"Max {result['version']}   [{result['stage'].upper()}]"]
    if "version_pin" in result:
        lines.append(result["version_pin"]["note"])
    if "activation" in result:
        current = result["activation"]
        lines.append(f"{result['verified']}/{result['expected']} archives verified. "
                     f"{current['enabled']} enabled, including {current['native_enabled']} native.")
        for key, label in (("native_disabled", "Native projects off"), ("content_disabled", "Content off")):
            if current[key]:
                lines.extend([label, *("  " + item for item in current[key])])
    if result.get("different_files"):
        lines.extend(["Changed or missing", *("  " + item for item in result["different_files"])])
    if "build" in result:
        lines.append(f"{result['build']['projects']} native projects, "
                     f"{result['build']['libraries']} verified libraries, none excluded.")
    return "\n".join(lines + ["", result["action"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("home", type=Path, help="Max instance home directory")
    parser.add_argument("launcher", type=Path, help="Launcher home containing the versions folder")
    parser.add_argument("--target", choices=TARGETS, default="panels", help="Reviewed release (default: panels)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = status(args.home, args.launcher, args.target)
    print(json.dumps(result, indent=2) if args.json else format_status(result))
    raise SystemExit(int(not result["ready"]))
