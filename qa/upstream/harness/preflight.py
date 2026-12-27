"""Verify manifest-bound upstream patches in fresh disposable checkouts; do not execute upstream code."""
import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

# Only these audited repositories are permitted; never accept arbitrary remote inputs.
ALLOWED={"redere1234/jei-horizon","redere1234/refined-storage-horizon","GearBox-MC/chunkmap","GearBox-MC/waila","Reaviik/InfinityRustMods","gtlux34/ae2-horizon"}
def verify(root,manifest):
    root=root.resolve(strict=True)
    manifest=manifest.resolve(strict=True)
    config=root/"git-config"
    config.touch(exist_ok=False)
    hooks=root/"empty-hooks"
    hooks.mkdir(exist_ok=False)
    env={k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=str(config),
               GIT_TERMINAL_PROMPT="0",GIT_ALLOW_PROTOCOL="https")
    def command(*args):
        return ["git","-c","core.hooksPath="+str(hooks),"-c","core.autocrlf=false",*args]
    def run(*args):
        subprocess.run(command(*args),env=env,check=True)
    entries=json.loads(manifest.read_text(encoding="utf-8"))
    if not entries or not isinstance(entries,list): raise ValueError("No approved candidates")
    seen=set()
    for e in entries:
        ident=e["id"]
        repo=e["upstream"]; commit=e["base"]
        if not re.fullmatch(r"[a-z0-9-]+",ident) or ident in seen or repo not in ALLOWED or not re.fullmatch(r"[0-9a-f]{40}",commit):
            raise ValueError("Invalid candidate identity")
        seen.add(ident)
        p=(manifest.parent/e["patch"]).resolve(strict=True)
        # Patches reside in manifest directory or descendant.
        if not p.is_relative_to(manifest.parent) or hashlib.sha256(p.read_bytes()).hexdigest()!=e["sha256"]:
            raise ValueError("Patch identity mismatch")
        dest=root/ident
        dest.mkdir(exist_ok=False)
        run("init","--template=",str(dest))
        run("-C",str(dest),"remote","add","origin","https://github.com/"+repo+".git")
        run("-C",str(dest),"fetch","--depth=1","--no-tags","origin",commit)
        actual=subprocess.check_output(command("-C",str(dest),"rev-parse","FETCH_HEAD"),env=env).decode().strip()
        if actual!=commit: raise ValueError("Upstream identity mismatch")
        run("-C",str(dest),"checkout","--detach",commit)
        run("-C",str(dest),"apply","--index","--check",str(p))
        run("-C",str(dest),"apply","--index",str(p))
        run("-C",str(dest),"diff","--cached","--check")
        run("-C",str(dest),"diff","--cached","--name-status")
        print(f"{ident}: exact base + patch apply PASS; build/gameplay NOT RUN",flush=True)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",type=Path,required=True);ap.add_argument("--manifest",type=Path,required=True)
    a=ap.parse_args();verify(a.root,a.manifest)
if __name__=="__main__":main()
