import json,tempfile,unittest,runpy,zipfile,tomllib,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
build=runpy.run_path(str(root/'tools/build-pack.py'))
resolve=build['resolve']
read=build['read']
class Safety(unittest.TestCase):
    def test_exclusive(self):
        for a,b in [('ironfurnaces','ironfurnaces_foundry'),('jei_horizon','jei_hzn'),('mekanism','mekanism_horizon')]:
            with self.assertRaises(ValueError):resolve({a:{},b:{}})
    def test_dependencies(self):
        for bad in [{},{'lib':{'version':'2.0.0'}}]:
            with self.assertRaises(ValueError):resolve({'x':{'dependencies':{'lib':'^1'}},**bad})
    def test_cycle(self):
        with self.assertRaises(ValueError):resolve({i:{'version':'1.0.1','dependencies':{j:'^1'}} for i,j in [('a','b'),('b','a')]})
    def test_network_evidence(self):
        record=read('tests/network.json')
        self.assertEqual(record['pack'],hashlib.sha256((root/'dist/horizon-infinity-0.1.0-experimental.1.hpack').read_bytes()).hexdigest())
        self.assertIn('state=online',record['controller']['state'])
        self.assertIn('powered=true',record['drive']['state'])
        self.assertIn('ae2:item_storage_cell_1k',record['cell'])
        self.assertIn('minecraft:iron_ingot',record['chest'])
    def test_sha256_file(self):
        pack=(root/'dist/horizon-infinity-0.1.0-experimental.1.hpack')
        expected=hashlib.sha256(pack.read_bytes()).hexdigest()+'  '+pack.name+'\n'
        self.assertEqual((root/'dist'/(pack.name+'.sha256')).read_bytes(),expected.encode())
    def test_link(self):
        with self.assertRaises(ValueError):resolve({'x':{'wasm':{'linked':{'lib':'bad'}}},'lib':{'wasm':{'sha512':'good'}}})
    def test_identity(self):
        pins=read('pack/pack.lock.json')
        with zipfile.ZipFile((root/'dist/horizon-infinity-0.1.0-experimental.1.hpack')) as z:
            self.assertEqual(z.namelist(),['horizon-modpack.toml'])
            m=tomllib.loads(z.read(z.namelist()[0]).decode())
            self.assertEqual(len(m['mods']),len(pins))
            self.assertEqual({p['id']:p['sha256'] for p in m['mods']},{k:v['sha256'] for k,v in pins.items()})
    def test_rejection(self):
        self.assertEqual(len(read('database/rejected-cables.json')['recipe_review']),3)
        self.assertNotIn('infinity_nexus_cables',read('pack/pack.lock.json'))
    def test_migration(self):
        apply=runpy.run_path(str(root/'tools/generate-configs.py'))['apply']
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            apply(p)
            f=p/'config/gearbox_veinminer-common.toml'
            self.assertEqual(tomllib.loads(f.read_text())['max_blocks'],64)
            f.write_text('max_blocks = 12')
            apply(p)
            self.assertEqual(f.read_text(),'max_blocks = 12')
    def test_coverage(self):
        rows=read('database/compatibility.json')
        self.assertEqual({r['projectID'] for r in rows},{r['projectID'] for r in read('database/atm10-original.json')['files']})
        self.assertEqual(len(rows),len({r['projectID'] for r in rows}))
        ports=read('database/horizon-ports.json')
        worlds={'datapack:'+key for key in read('pack/world-packs.json')}
        for r in rows:self.assertTrue(set(r['ports'])<=ports.keys() | worlds)
    def test_archive(self):
        core=root/'dist/infinity_core-0.1.0.hmod'
        with zipfile.ZipFile(core) as z:
            for name in z.namelist():
                if '/recipe/' in name:
                    item=json.loads(z.read(name))['result']['id'].split(':')[1]
                    self.assertIn('data/infinity_core/horizon/item/'+item+'.json',z.namelist())
