import tempfile
from pathlib import Path
import enterprise as e, genesis as g, sentinel as s, synapse as y, vault as v
with tempfile.TemporaryDirectory() as tmp:
 for m in (e,g,s,y,v):m.DB=Path(tmp)/(m.__name__+'.sqlite3');m.init()
 agents={a:a for _,roles in e.TEMPLATES.values() for a in roles}
 assert e.register({'project':'JW','name':'CRM','scope':'read only'})['status']=='unconnected'
 for p in e.TEMPLATES:assert e.launch({'project':p,'objective':'fixture'},agents)['id']
 r=g.run({'project':'CODEX','agent':'B10-A01','objective':'fixture','mode':'fixture'},agents)
 def blocked(fn):
  try:fn()
  except ValueError:return
  raise AssertionError('Expected rejection')
 blocked(lambda:e.deliver({'project':'CODEX','run_id':r['id']}))
 s.audit({'id':r['id'],'decision':'pass','evidence':'Fixture routing reviewed'})
 g.review({'id':r['id'],'decision':'approve'})
 blocked(lambda:e.deliver({'project':'JW','run_id':r['id']}))
 a=e.deliver({'project':'CODEX','run_id':r['id']});assert e.deliver({'project':'CODEX','run_id':r['id']})['id']==a['id']
 e.record({'project':'CODEX','label':'estimate','cost_cents':100,'value_cents':500});assert e.snapshot()['totals'][0]['net_estimate_cents']==400
 s.policy({'stopped':True,'limit_runs':100});blocked(lambda:e.launch({'project':'CODEX','objective':'test'},agents))
 print('Enterprise component tests passed')
