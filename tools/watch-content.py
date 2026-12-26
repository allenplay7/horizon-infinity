"""Inspect only new candidate archives. Keep the tested group unchanged."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
scan = runpy.run_path(str(ROOT / "tools/catalog-content.py"))


def changes(registry, known, previous):
    seen = {(k, r["version"], r["sha256"]) for k, values in known.items()
            for r in values if r["kind"] != "unverified"}
    cached = {(r["id"], r["version"], r["sha256"]):r for r in previous if r["kind"] != "unverified"}
    tasks, results = [], []
    for mod_id, project in sorted(registry.items()):
        if project["kind"] != "mod":
            continue
        for pin in project["versions"]:
            identity = (mod_id, pin["version"], pin["sha256"])
            if pin["game"] not in scan["GAMES"] or identity in seen:
                continue
            if identity in cached:
                results.append(cached[identity])
            else:
                tasks.append((mod_id,project,pin))
    if sum(p["size"] for _,_,p in tasks) > scan["MAX_TOTAL"]:
        raise ValueError("New archives exceed scan budget")
    with ThreadPoolExecutor(4) as pool:
        for row, _, _ in pool.map(lambda t: scan["inspect_release"](t, [ROOT/".cache"], False), tasks):
            fields = ("id","version","sha256","kind","game","side","source","license","dependencies",
                      "incompatible","external_jars","warnings","error")
            results.append({k:row[k] for k in fields if k in row})
    return sorted(results, key=lambda r:(r["id"],r["version"],r["sha256"]))


if __name__ == "__main__":
    read = scan["read"]
    path = ROOT / "database/content-updates.json"
    inventory = read("database/content-catalog.json")["release_inventory"]
    previous = json.loads(path.read_bytes()) if path.exists() else []
    report = changes(read("database/horizon-ports.json"), inventory, previous)
    path.write_bytes((json.dumps(report, indent=2, sort_keys=True) + "\n").encode())
    print(len(report), "releases outside the reviewed catalog")
