import os,sys,subprocess,tempfile,shutil,time,json,urllib.request,urllib.error
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
 for p in Path('.').glob('*.py'):shutil.copy(p,tmp)
 shutil.copy('index.html',tmp)
 token='operator-test-secret-123456789'; reviewer='reviewer-test-secret-123456789'
 p=subprocess.Popen([sys.executable,'server.py'],cwd=tmp,env={**os.environ,'CODEX_TOKEN':token,'CODEX_REVIEWER_TOKEN':reviewer,'CODEX_BIND':'127.0.0.1'},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 def call(path,body=None,key=token):
  req=urllib.request.Request('http://127.0.0.1:8765/api/'+path,data=None if body is None else json.dumps(body).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=3) as r:return json.load(r)
 try:
  for _ in range(40):
   try:call('runtime');break
   except OSError:time.sleep(.1)
  else:raise RuntimeError('startup failed')
  try:call('runtime',key='wrong');raise AssertionError('unauthorized')
  except urllib.error.HTTPError as e:assert e.code==401
  assert len(call('awakening')['agents'])==67
  skill=call('genesis/run',{'project':'CODEX','agent':'B06-A02','objective':'Cash flow test','mode':'skill','skill':'cash_flow','payload':{'inflows':['10.50'],'outflows':['2.25']}})
  assert skill['status']=='review'
  record=next(r for r in call('genesis')['runs'] if r['id']==skill['id'])
  assert json.loads(record['output'])['result']['net']=='8.25'
  try:call('genesis/run',{'project':'CODEX','agent':'B02-A01','objective':'Unauthorized skill','mode':'skill','skill':'cash_flow','payload':{}});raise AssertionError('skill bypass')
  except urllib.error.HTTPError as e:assert e.code==400
  w=call('synapse/create',{'project':'CODEX','name':'Integration','steps':[{'key':'a','agent':'B02-A01','objective':'fixture'},{'key':'b','agent':'B08-A01','objective':'fixture audit','deps':['a']}]})['id']
  call('runtime/configure',{'id':w,'enabled':True})
  def wait(agent):
   for _ in range(40):
    rows=call('synapse')['steps'];r=next(x for x in rows if x['workflow']==w and x['agent']==agent)
    if r['status']=='review':return r
    time.sleep(.2)
   raise AssertionError('worker did not dispatch')
  a=wait('B02-A01');assert call('runtime')['step_counts']['queued']==1
  try:call('synapse/control',{'id':w,'step':a['id'],'action':'approve'});raise AssertionError('audit bypass')
  except urllib.error.HTTPError as e:assert e.code==400
  call('sentinel/audit',{'id':a['run_id'],'decision':'pass','evidence':'Fixture routing checked'},reviewer)
  call('synapse/control',{'id':w,'step':a['id'],'action':'approve'})
  b=wait('B08-A01');assert b['status']=='review'
  call('runtime/configure',{'id':w,'enabled':False});assert w not in call('runtime')['enabled_workflows']
  backup=call('resilience/backup',{})['backup_id'];assert call('resilience/verify',{'id':backup})['verified']
  print('PASS: HTTP auth, background dispatch, audit gate, dependent dispatch, disable, backup verification')
 finally:p.terminate();p.wait(timeout=5)
