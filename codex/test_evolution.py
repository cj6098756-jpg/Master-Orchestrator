import tempfile, pathlib, unittest
import evolution as e, sentinel as s
class Test(unittest.TestCase):
 def test_lifecycle(self):
  with tempfile.TemporaryDirectory() as d:
   e.DB=pathlib.Path(d)/'e.db';s.DB=pathlib.Path(d)/'s.db';e.init();s.init()
   def create(deps=[]):return e.create(dict(project='RENKO-ATLAS',name='skill',deficiency='gap',version='1',deps=deps))['id']
   def bench(i,score):return e.benchmark(dict(id=i,cases=[dict(baseline=.5,candidate=score)]*3,evidence='fixture',artifact='fixture'))
   def approve(i):
    e.audit(dict(id=i,decision='pass',evidence='review fixture'));e.promote(dict(id=i,reason='test'))
   i=create()
   with self.assertRaises(ValueError):e.promote(dict(id=i,reason='test'))
   self.assertFalse(bench(i,.4)['passed']);self.assertTrue(bench(i,.8)['passed']);approve(i)
   j=create([i]);bench(j,.8);approve(j)
   self.assertEqual(set(e.rollback(dict(id=i,reason='regression'))['withdrawn']),{i,j})
   k=create();bench(k,.8);e.audit(dict(id=k,decision='pass',evidence='review'));s.policy(dict(stopped=True,limit_runs=100))
   with self.assertRaises(ValueError):e.promote(dict(id=k,reason='test'))
if __name__=='__main__':unittest.main()
