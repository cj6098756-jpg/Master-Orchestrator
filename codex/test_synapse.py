import tempfile
from pathlib import Path
import synapse,genesis,vault,sentinel
with tempfile.TemporaryDirectory() as d:
 for m in (synapse,genesis,vault,sentinel):m.DB=Path(d)/(m.__name__+'.db');m.init()
 agents={'B02-A01':'Discovery','B08-A02':'Audit'}
 v={'project':'RENKO-ATLAS','name':'test','steps':[{'key':'a','agent':'B02-A01','objective':'find'},{'key':'b','agent':'B08-A02','objective':'review','deps':['a']}]}
 w=synapse.create(v,agents)['id'];r=synapse.advance({'id':w},agents);assert r['status']=='review';assert synapse.advance({'id':w},agents)['status']=='no_ready_step';rid=next(x['run_id'] for x in synapse.snapshot()['steps'] if x['id']==r['step']);sentinel.audit({'id':rid,'decision':'pass','evidence':'fixture reviewed'});synapse.control({'id':w,'step':r['step'],'action':'approve'});assert synapse.advance({'id':w},agents)['status']=='review';v['steps'][0]['deps']=['b']
 try:synapse.create(v,agents);raise AssertionError('cycle accepted')
 except ValueError:pass
 print('PASS: dependency gating, handoff, cycle rejection')
