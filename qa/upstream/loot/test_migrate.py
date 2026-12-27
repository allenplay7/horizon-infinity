import copy,json,subprocess,tempfile,unittest
from pathlib import Path
from migrate import checked_json,convert,inspect,patch_for
SAMPLES=json.loads((Path(__file__).resolve().parents[1]/"audit/fixtures/loot-samples.json").read_text())
class Tests(unittest.TestCase):
    def test_real_pinned_samples(self):
        for s in SAMPLES:
            table=checked_json(s["source"])
            old=copy.deepcopy(table)
            result=convert(table,s["item"])
            want=copy.deepcopy(old)
            del want["pools"][0]["conditions"]
            want["pools"][0]["condition"]={"type":"minecraft:survives_explosion"}
            self.assertEqual(result,want)
            self.assertEqual(table,old)
            self.assertIsNone(convert(result,s["item"]))
    def test_reject_ambiguous_and_preserve(self):
        s=SAMPLES[0]; t=checked_json(s["source"])
        t["pools"][0]["conditions"].append({"condition":"minecraft:random_chance","chance":0.3})
        old=copy.deepcopy(t)
        with self.assertRaises(ValueError): convert(t,s["item"])
        self.assertEqual(t,old)
    def test_duplicate_keys(self):
        with self.assertRaises(ValueError): checked_json('{"type":"a","type":"b"}')
    def test_immutable_git_tree_and_diff(self):
        s=SAMPLES[0]; ns,item=s["item"].split(":")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); prefix=f"data/{ns}/loot_table/blocks/"
            target=root/prefix/(item+".json"); target.parent.mkdir(parents=True)
            source=s["source"].rstrip("\n").encode(); target.write_bytes(source)
            subprocess.run(["git","init","-q",d],check=True)
            subprocess.run(["git","-C",d,"add","."],check=True)
            subprocess.run(["git","-C",d,"commit","-qm","fixture"],check=True)
            commit=subprocess.check_output(["git","-C",d,"rev-parse","HEAD"]).decode().strip()
            target.write_text('{"edited":true}')
            fixes,issues,records=inspect(root,commit,prefix,ns)
            self.assertEqual((len(fixes),len(issues)),(1,0))
            self.assertEqual(fixes[0][1],source)
            self.assertEqual(target.read_text(),'{"edited":true}')
            target.write_bytes(source)
            p=root/"candidate.patch"; p.write_text(patch_for(fixes))
            subprocess.run(["git","-C",d,"apply","--check",str(p)],check=True)
            subprocess.run(["git","-C",d,"apply",str(p)],check=True)
            self.assertEqual(checked_json(target.read_bytes()),convert(checked_json(source),s["item"]))
if __name__=="__main__": unittest.main()
