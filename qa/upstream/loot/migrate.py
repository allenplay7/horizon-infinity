"""Read-only exact-commit loot migration. Emits a patch, never modifies checkout."""
import argparse
import copy
import difflib
import hashlib
import json
import subprocess
from pathlib import Path, PurePosixPath

EXPLOSION = "minecraft:survives_explosion"
TARGETS = {
    "ae2": ("gtlux34/ae2-horizon", "b43a0e3207e0155b156149d146a5e4c3547a3fbc", "data/ae2/loot_table/blocks/", "ae2"),
    "rs": ("redere1234/refined-storage-horizon", "96c2e9075746a59d33f0f2ec3047920b7b3c00df", "data/refined_storage_horizon/loot_table/blocks/", "refined_storage_horizon"),
    "miner": ("Reaviik/InfinityRustMods", "84c0fc8cc5f2adab964283364c517850ad7519ed", "infinity_nexus_miner/data/infinity_nexus_miner/loot_table/blocks/", "infinity_nexus_miner"),
}

def checked_json(raw):
    def unique(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError(f"Duplicate JSON key: {k}")
            d[k] = v
        return d
    def bad_constant(s):
        raise ValueError(f"Invalid JSON constant: {s}")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad_constant)

def legacy(value):
    if isinstance(value, dict):
        return value.get("condition") == EXPLOSION or any(legacy(v) for v in value.values())
    if isinstance(value, list):
        return any(legacy(v) for v in value)
    return False

def convert(table, item):
    if not legacy(table):
        return None
    if not isinstance(table, dict) or table.get("type") != "minecraft:block" or set(table) - {"type", "pools", "random_sequence"}:
        raise ValueError("Unreviewed loot table")
    namespace, name = item.split(":", 1)
    if "random_sequence" in table and table["random_sequence"] != f"{namespace}:blocks/{name}":
        raise ValueError("Unreviewed random sequence")
    pools = table.get("pools")
    if not isinstance(pools, list) or len(pools) != 1 or not isinstance(pools[0], dict):
        raise ValueError("Unreviewed pool count")
    pool = pools[0]
    if (set(pool) - {"rolls", "bonus_rolls", "entries", "conditions"}
        or type(pool.get("rolls")) not in (int, float) or pool["rolls"] != 1
        or type(pool.get("bonus_rolls", 0)) not in (int, float) or pool.get("bonus_rolls", 0) != 0
        or pool.get("entries") != [{"type":"minecraft:item", "name":item}]
        or pool.get("conditions") != [{"condition":EXPLOSION}]):
        raise ValueError("Unreviewed pool; preserve original")
    result = copy.deepcopy(table)
    del result["pools"][0]["conditions"]
    result["pools"][0]["condition"] = {"type":EXPLOSION}
    return result

def git(repo, *args):
    return subprocess.check_output(["git","-C",str(repo),*args])

def inspect(repo, commit, prefix, namespace):
    actual = git(repo,"rev-parse",commit+"^{commit}").decode().strip()
    if actual != commit:
        raise ValueError("Wrong immutable commit")
    entries = git(repo,"ls-tree","-r","-z",commit,"--",prefix).split(b"\0")
    fixes, issues, records = [], [], []
    for entry in entries:
        if not entry: continue
        meta, path_b = entry.split(b"\t",1)
        mode, kind, blob = meta.decode().split()
        path = path_b.decode("utf-8")
        if not path.startswith(prefix) or not path.endswith(".json"): continue
        rel = path[len(prefix):-5]
        if mode != "100644" or kind != "blob" or not rel or any(c in path for c in "\r\n\t\\") or any(p in (".","..") for p in PurePosixPath(rel).parts):
            issues.append({"path":path,"error":"unexpected Git tree entry"})
            continue
        old = git(repo,"cat-file","blob",blob)
        try:
            table = checked_json(old)
            result = convert(table,namespace+":"+rel)
            if result is None:
                records.append({"path":path,"status":"unchanged","blob":blob})
                continue
            # Preserve original trailing newline state, use conventional UTF-8 JSON.
            new = json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False).encode() + (b"\n" if old.endswith(b"\n") else b"")
            if checked_json(new) != result:
                raise ValueError("round-trip mismatch")
            records.append({"path":path,"status":"converted","blob":blob,"new_sha256":hashlib.sha256(new).hexdigest()})
            fixes.append((path,old,new))
        except (ValueError,TypeError,UnicodeError) as exc:
            issues.append({"path":path,"error":str(exc)})
    if not records and not issues:
        raise ValueError("No tables found; wrong tree or layout")
    return fixes, issues, records

def patch_for(fixes):
    # Unified diffs need explicit no-final-newline markers.
    acc=[]
    for path,old,new in fixes:
        for line in difflib.unified_diff(old.decode().splitlines(keepends=True),new.decode().splitlines(keepends=True),fromfile="a/"+path,tofile="b/"+path):
            acc.append(line if line.endswith("\n") else line+"\n\\ No newline at end of file\n")
    return "".join(acc)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("target",choices=TARGETS)
    ap.add_argument("repo",type=Path)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    owner,commit,prefix,ns=TARGETS[args.target]
    fixes,issues,records=inspect(args.repo,commit,prefix,ns)
    args.output.mkdir(parents=True,exist_ok=False)
    report={"upstream":owner,"commit":commit,"converted":len(fixes),"unchanged":sum(r["status"]=="unchanged" for r in records),"issues":issues,"records":records}
    (args.output/"audit.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    if issues:
        print(f"Blocked: {len(issues)} tables require manual review, no patch written")
        return 2
    (args.output/"canonical-loot.patch").write_text(patch_for(fixes),encoding="utf-8",newline="\n")
    print(f"{len(fixes)} converted; {report['unchanged']} unchanged. No checkout files modified.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
