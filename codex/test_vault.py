import tempfile,unittest
from pathlib import Path
import vault
class VaultTest(unittest.TestCase):
 def test_scope_revision(self):
  with tempfile.TemporaryDirectory() as d:
   vault.DB=Path(d)/'test.db';vault.init();v=dict(project='RENKO-ATLAS',level='L2',namespace='B02.2.1',title='Evidence',content='sample',source='fixture');r=vault.create(v);a='B02-A01';vault.grant(dict(agent=a,project=v['project'],namespace=v['namespace'],allow=True));self.assertEqual(vault.retrieve(a,v['project']),[]);vault.review(dict(id=r['id'],decision='approve'));self.assertEqual(len(vault.retrieve(a,v['project'])),1);self.assertEqual(vault.retrieve('B02-A02',v['project']),[]);self.assertEqual(vault.retrieve(a,'JW'),[]);r2=vault.create(dict(v,previous=r['id']));vault.review(dict(id=r2['id'],decision='approve'));self.assertEqual(vault.retrieve(a,v['project'])[0]['version'],2);vault.grant(dict(agent=a,project=v['project'],namespace=v['namespace'],allow=False));self.assertEqual(vault.retrieve(a,v['project']),[]);self.assertRaises(ValueError,vault.grant,dict(agent='B03-A01',project=v['project'],namespace=v['namespace'],allow=True))
if __name__=='__main__':unittest.main()
