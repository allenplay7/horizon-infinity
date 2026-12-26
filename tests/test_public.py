"""Keep player guidance and evidence consistent with the two profiles."""
import hashlib,json,re,unittest
from pathlib import Path
from urllib.parse import urlsplit,unquote
root=Path(__file__).resolve().parents[1]
def load(p):return json.loads((root/p).read_bytes())
class Publication(unittest.TestCase):
    def test_local_links(self):
        for f in root.rglob('*.md'):
            if any(k in f.parts for k in ['.git','.cache']):continue
            for link in re.findall(r'\]\(([^)]+)\)',f.read_text('utf8')):
                url=urlsplit(link.strip('<>'))
                if url.scheme or not url.path:continue
                self.assertTrue((f.parent/unquote(url.path)).exists(),(f.name,url.path))
    def test_public_coverage(self):
        pages='\n'.join((root/f'docs/ports/{name}.md').read_text('utf8') for name in ['available','missing'])
        for f in load('database/atm10-original.json')['files']:
            self.assertEqual(pages.count('<'+f['url']+'>'),1,f['slug'])
    def test_storage_evidence(self):
        result=load('tests/storage.json')
        self.assertEqual(result['beforeRestart'],result['afterReconnect'])
        self.assertIn('2L',result['afterReconnect'][0])
        self.assertIn('minecraft:iron_ingot',result['destination'])
        self.assertIn('count: 2',result['destination'])
        self.assertNotIn('minecraft:iron_ingot',result['drive'])
        self.assertIn('infinity_core:infinity_core',result['inventory'])
        self.assertIn('infinity_expedition_core:infinity_core',result['questCriteria'])
    def test_evidence(self):
        report=load('tests/native-network.json')
        pins=load('pack/native.lock.json')
        for target in ['client','server']:
            self.assertEqual({m['id']:m['version'] for m in report['mods'][target]},{i:v['version'] for i,v in pins.items()})
        files=[*(root/'dist').glob('*.hmod'),*(root/'progression/build').glob('*.hmod'),*(root/'integrations/materials/build').glob('*.hmod')]
        # The three-project network check exercised the base content lock only.
        base = load('pack/content.lock.json')
        files = [p for p in files if p.name in {v['file'] for v in base.values()}]
        self.assertCountEqual((p.name for p in files), (v['file'] for v in base.values()))
        self.assertEqual(len(files),6)
        self.assertEqual({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
                         {v['file']: v['sha256'] for v in base.values()})
        # Preserve the exact Frontier archive exercised by the original three-project run.
        frontier = base['infinity_expedition_frontier']
        original = root/'progression/build/infinity_expedition_frontier-0.1.0.hmod'
        self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(), report['packages'][original.name])
        historical = [original if p.name == frontier['file'] else p for p in files]
        hashes=[v['sha256'] for v in load('pack/pack.lock.json').values()]+[hashlib.sha256(p.read_bytes()).hexdigest() for p in historical]
        self.assertCountEqual(report['packages'].values(),hashes)
        self.assertIn('2 claims',report['loot']['afterRestart'])
        self.assertIn('ironfurnaces:silver_furnace',report['silver'])
        self.assertTrue(report['xp'].endswith(': 17'))
        self.assertEqual(report['engineCrashes'],0)
        for ore in ('lead','tin','uranium','fluorite','osmium'):
            self.assertGreater(sum(v['count'] for k,v in report['oreSurvey']['blocks'].items() if k.endswith(ore+'_ore')),0)

