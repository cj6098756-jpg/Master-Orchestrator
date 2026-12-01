import tempfile
from pathlib import Path
import genesis,vault,sentinel,synapse
with tempfile.TemporaryDirectory() as t:
 for m in (genesis,vault,sentinel,synapse):m.DB=Path(t)/(m.__name__+'.db');m.init()
 agents=vault.AGENTS;a=next(iter(agents));v={'agent':a,'project':'RENKO-ATLAS','objective':'test','mode':'fixture'}
 def denied(fn):
  try:fn()
  except ValueError:return
  raise AssertionError('expected denial')
 r=genesis.run(v,agents);denied(lambda:genesis.review({'id':r['id'],'decision':'approve'}))
 sentinel.audit({'id':r['id'],'decision':'fail','evidence':'Fixture failure evidence'});denied(lambda:sentinel.gate(r['id']))
 sentinel.audit({'id':r['id'],'decision':'pass','evidence':'Fixture routing verified'});sentinel.gate(r['id'])
 with genesis.connect() as c:c.execute('UPDATE runs SET output=? WHERE id=?',('changed',r['id']))
 denied(lambda:sentinel.gate(r['id']))
 sentinel.audit({'id':r['id'],'decision':'pass','evidence':'Changed fixture reviewed'});genesis.review({'id':r['id'],'decision':'approve'})
 w=synapse.create({'project':'RENKO-ATLAS','name':'test','steps':[{'key':'a','agent':a,'objective':'test'}]},agents)['id'];step=synapse.advance({'id':w},agents)['step'];denied(lambda:synapse.control({'id':w,'step':step,'action':'approve'}))
 sentinel.policy({'stopped':True,'limit_runs':100});denied(lambda:genesis.run(v,agents));sentinel.policy({'stopped':False,'limit_runs':2});denied(lambda:genesis.run(v,agents))
 print('PASS: audit gate, rejection, integrity, approval, workflow gate, stop, quota')
