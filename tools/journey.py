"""Exercise a local survival world with ordinary movement, mining and slot clicks only."""
import json
from pathlib import Path
import subprocess
import sys
import time

ACTIONS = frozenset("state goto break place interact look inventory menu click-slot open-inventory close select use-item collect find-block block blocks pause resume wait effects entities".split())


class Journey:
    def __init__(self, ctl, socket="TestOne.sock"):
        self.ctl, self.socket = str(ctl), socket

    def call(self, action, *args):
        if action not in ACTIONS:
            raise ValueError(f"Action not allowed for survival: {action}")
        command = [action, *map(str, args)]
        result = subprocess.run([self.ctl, "--socket", self.socket, "--timeout", "30", *command],
                                capture_output=True, timeout=40)
        data = json.loads(result.stdout)
        with Path("journey.jsonl").open("a", encoding="utf8") as stream:
            stream.write(json.dumps({"action":command,"response":data}, separators=(",",":"))+"\n")
        if result.returncode or data.get("error"):
            raise ValueError(data)
        return data

    def mine(self, pos, pick="wooden_pickaxe", retries=10):
        block = self.call("block", *pos)["block"]
        if block == "minecraft:air":
            return
        soft = {"minecraft:"+name for name in ("snow", "dirt", "grass_block", "spruce_leaves", "gravel", "sand")}
        stone = {"minecraft:"+name for name in ("stone", "granite", "tuff", "andesite", "diorite", "deepslate", "coal_ore")}
        if pick != "wooden_pickaxe":
            stone.update({"minecraft:iron_ore", "minecraft:copper_ore"})
        if block not in soft | stone:
            raise ValueError(f"Unplanned block {block} at {pos}")
        self.call("select", "3" if block in soft else pick)
        result = self.call("break", *pos)
        if result.get("ok") and result["block"] in ("minecraft:gravel", "minecraft:sand") and retries:
            self.call("wait", 6)
            return self.mine(pos, pick, retries - 1)
        if not result.get("ok") or result["block"] != "minecraft:air":
            raise ValueError(result)
        print(pos, block, flush=True)

    def descend(self, steps, pick="wooden_pickaxe"):
        for _ in range(steps):
            x,y,z = self.call("state")["player"]["block_pos"]
            for dy in (1,0,-1):
                self.mine((x+1, y+dy, z), pick)
            if self.call("block",x+1,y-2,z)["block"] in ("minecraft:air","minecraft:water","minecraft:lava"):
                raise ValueError("Missing stair support")
            self.call("goto",x+1,y-1,z,"--near",0.28,"--timeout",4)
            self.call("wait",10)
            actual = self.call("state")["player"]["block_pos"]
            if actual != [x+1,y-1,z]:
                raise ValueError(f"Unexpected position {actual}")

    def craft(self, cells, output):
        """Place one ingredient per specified grid position, then take the result."""
        initial = self.call("menu")
        if initial.get("carried") or any(s["slot"] >= 100 and s["slot"] <= 200 for s in initial["slots"]):
            raise ValueError("Start with empty hands and an empty crafting grid")
        for item, positions in cells.items():
            for dest in positions:
                menu = self.call("menu")
                source = next((s for s in menu["slots"] if s["slot"] < 36
                               and s["stack"]["item"] == item), None)
                if not source:
                    raise ValueError("Missing ingredient " + item)
                self.call("click-slot", source["slot"])
                self.call("click-slot", 100 + dest, "right")
                if source["stack"]["count"] > 1:
                    self.call("click-slot", source["slot"])
        time.sleep(.2)
        result = next((s for s in self.call("menu")["slots"] if s["slot"] == 200), None)
        if not result or result["stack"]["item"] != output:
            raise ValueError(f"Expected {output}, got {result}")
        self.call("click-slot", 200, "shift")
        return result["stack"]


if __name__ == "__main__":
    journey = Journey(sys.argv[1])
    state = journey.call("state")
    if state["gamemode"] != "survival" or not state["player"]:
        raise SystemExit("Wait for the survival player to spawn")
    for command in sys.argv[2:]:
        parts = command.split()
        print(json.dumps(journey.call(*parts), separators=(",",":"))[:800])

