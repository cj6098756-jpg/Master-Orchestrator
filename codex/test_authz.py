import json, os, socket, sqlite3, subprocess, sys, tempfile, shutil, time, urllib.error, urllib.request
from pathlib import Path
token='operator-test-secret-123456789'
reviewer='reviewer-test-secret-123456789'

def free_port():
 s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close();return port

def start(tmp, port, projects=None):
 env={k:v for k,v in os.environ.items() if k not in ('OPENAI_API_KEY','CODEX_MODEL')}
 env.update({'CODEX_TOKEN':token,'CODEX_REVIEWER_TOKEN':reviewer,'CODEX_BIND':'127.0.0.1','CODEX_PORT':str(port)})
 if projects:env['CODEX_OPERATOR_PROJECTS']=projects
 return subprocess.Popen([sys.executable,'server.py'],cwd=tmp,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def call(port, path, body=None, key=token, method=None):
 if method is None:method='POST' if body is not None else 'GET'
 headers={'Content-Type':'application/json'}
 if key is not None:headers['Authorization']='Bearer '+key
 req=urllib.request.Request('http://127.0.0.1:%s/api/%s'%(port,path),data=None if body is None else json.dumps(body).encode(),headers=headers,method=method)
 try:
  with urllib.request.urlopen(req,timeout=3) as r:return r.status,json.load(r)
 except urllib.error.HTTPError as e:
  raw=e.read()
  try:payload=json.loads(raw) if raw else {}
  except json.JSONDecodeError:payload={}
  return e.code,payload

def wait(port):
 for _ in range(50):
  try:
   if call(port,'runtime')[0]==200:return
  except OSError:pass
  time.sleep(.1)
 raise RuntimeError('startup failed')

def stop(proc):
 proc.terminate()
 try:proc.wait(timeout=5)
 except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)

with tempfile.TemporaryDirectory() as tmp:
 tmp=Path(tmp)
 for p in Path('.').glob('*.py'):shutil.copy(p,tmp)
 shutil.copy('index.html',tmp)
 port=free_port();proc=start(tmp,port)
 try:
  wait(port)
  shell=urllib.request.urlopen('http://127.0.0.1:%s/'%port,timeout=3)
  assert shell.status==200 and b'CODEX' in shell.read()
  assert call(port,'vault',key=None)[0]==401
  assert call(port,'vault',key='wrong-token-not-the-operator')[0]==401
  assert call(port,'vault',key=reviewer)[0]==403
  assert call(port,'genesis/review',{'id':'missing','decision':'approve'},reviewer)[0]==403
  assert call(port,'workspace',{'revision':0,'state':{'tasks':{},'agents':{},'events':[],'lab':[],'skills':[]}},reviewer,'PUT')[0]==403
  assert call(port,'workspace',key=reviewer)[0]==403
  assert call(port,'sentinel/audit',{'id':'missing','decision':'pass','evidence':'not an audit'})[0]==403
  created=call(port,'vault/create',{'project':'RENKO-ATLAS','level':'L2','namespace':'B02.2.1','title':'Evidence','content':'renko-visible','source':'fixture'})
  assert created[0]==200,created
  assert call(port,'vault/review',{'id':created[1]['id'],'decision':'approve'})[0]==200
  assert call(port,'vault/grant',{'agent':'B02-A01','project':'RENKO-ATLAS','namespace':'B02.2.1','allow':True})[0]==200
  assert len(call(port,'vault/retrieve',{'agent':'B02-A01','project':'RENKO-ATLAS'})[1]['records'])==1
  assert call(port,'vault/grant',{'agent':'B02-A01','project':'RENKO-ATLAS','namespace':'B02.2.1','allow':False})[0]==200
  assert call(port,'vault/retrieve',{'agent':'B02-A01','project':'RENKO-ATLAS'})[1]['records']==[]
  before=call(port,'vault')[1]
  forged_agent=call(port,'vault/retrieve',{'agent':'B99-A99','project':'RENKO-ATLAS'})
  assert forged_agent[0]==400 and 'records' not in forged_agent[1]
  forged_project=call(port,'vault/create',{'project':'FORGED','level':'L2','namespace':'B02.2.1','title':'Nope','content':'should-not-store','source':'fixture'})
  assert forged_project[0]==403
  after=call(port,'vault')[1]
  assert [r['id'] for r in after['records']]==[r['id'] for r in before['records']]
  assert 'should-not-store' not in json.dumps(after)
  jw=call(port,'vault/create',{'project':'JW','level':'L2','namespace':'B02.2.1','title':'Private','content':'jw-secret-content','source':'fixture'})
  assert jw[0]==200,jw
  both=call(port,'vault')[1]
  assert {r['project'] for r in both['records']}=={'RENKO-ATLAS','JW'}
  jw_flow=call(port,'synapse/create',{'project':'JW','name':'Private flow','steps':[{'key':'a','agent':'B02-A01','objective':'jw-workflow-objective'}]})
  assert jw_flow[0]==200,jw_flow
  renko_flow=call(port,'synapse/create',{'project':'RENKO-ATLAS','name':'Visible flow','steps':[{'key':'a','agent':'B02-A01','objective':'renko-workflow-objective'}]})
  assert renko_flow[0]==200,renko_flow
  jw_run=call(port,'genesis/run',{'project':'JW','agent':'B02-A01','objective':'jw-run-objective','mode':'fixture'})
  assert jw_run[0]==200 and jw_run[1]['status']=='review',jw_run
  current=call(port,'workspace')
  assert current[0]==200,current
  saved=call(port,'workspace',{'revision':current[1]['revision'],'state':{'tasks':{'jw':{'note':'jw-workspace-secret'}},'agents':{},'events':[],'lab':[],'skills':[]}},method='PUT')
  assert saved[0]==200 and 'jw-workspace-secret' in json.dumps(call(port,'workspace')[1]),saved
  backup=call(port,'resilience/backup',{})
  assert backup[0]==200,backup
 finally:stop(proc)
 port=free_port();proc=start(tmp,port,'RENKO-ATLAS')
 try:
  wait(port)
  limited=call(port,'vault')
  assert limited[0]==200,limited
  blob=json.dumps(limited[1])
  assert 'jw-secret-content' not in blob and 'JW' not in {r['project'] for r in limited[1]['records']}
  assert any(r['content']=='renko-visible' for r in limited[1]['records'])
  assert call(port,'vault?project=JW')[0]==403
  assert call(port,'vault?project=FORGED')[0]==403
  scoped=call(port,'vault?project=RENKO-ATLAS')
  assert scoped[0]==200 and {r['project'] for r in scoped[1]['records']}=={'RENKO-ATLAS'}
  assert call(port,'vault/retrieve',{'agent':'B02-A01','project':'JW'})[0]==403
  syn=call(port,'synapse')
  assert syn[0]==200 and 'jw-workflow-objective' not in json.dumps(syn[1]) and 'renko-workflow-objective' in json.dumps(syn[1])
  assert jw_flow[1]['id'] not in [w['id'] for w in syn[1]['workflows']]
  nexus=call(port,'nexus')
  assert nexus[0]==200 and 'Private flow' not in json.dumps(nexus[1]) and 'Visible flow' in json.dumps(nexus[1])
  gen=call(port,'genesis')
  assert gen[0]==200 and 'jw-run-objective' not in json.dumps(gen[1])
  assert call(port,'vault/review',{'id':jw[1]['id'],'decision':'approve'})[0]==403
  assert call(port,'synapse/advance',{'id':jw_flow[1]['id'],'project':'RENKO-ATLAS'})[0]==403
  assert call(port,'synapse/advance',{'id':renko_flow[1]['id']})[0]==200
  assert call(port,'genesis/review',{'id':jw_run[1]['id'],'decision':'approve'})[0]==403
  assert call(port,'runtime/configure',{'id':jw_flow[1]['id'],'enabled':True})[0]==403
  assert call(port,'sentinel/audit',{'id':jw_run[1]['id'],'decision':'pass','evidence':'cross project audit attempt'},reviewer)[0]==403
  queue=call(port,'sentinel/review-queue',key=reviewer)
  assert queue[0]==200 and jw_run[1]['id'] not in [r['id'] for r in queue[1]['runs']]
  with sqlite3.connect(tmp/'vault.sqlite3') as c:assert c.execute('SELECT status FROM records WHERE id=?',(jw[1]['id'],)).fetchone()[0]=='draft'
  with sqlite3.connect(tmp/'synapse.sqlite3') as c:assert c.execute('SELECT status FROM steps WHERE workflow=?',(jw_flow[1]['id'],)).fetchone()[0]=='queued'
  with sqlite3.connect(tmp/'genesis.sqlite3') as c:assert c.execute('SELECT status FROM runs WHERE id=?',(jw_run[1]['id'],)).fetchone()[0]=='review'
  denied=call(port,'workspace')
  assert denied[0]==403 and 'jw-workspace-secret' not in json.dumps(denied[1])
  replacement=call(port,'workspace',{'revision':saved[1]['revision'],'state':{'tasks':{},'agents':{},'events':['replaced-by-limited'],'lab':[],'skills':[]}},method='PUT')
  assert replacement[0]==403
  with sqlite3.connect(tmp/'workspace.sqlite3') as c:
   stored=c.execute('SELECT data FROM workspace WHERE id=1').fetchone()[0]
  assert 'jw-workspace-secret' in stored and 'replaced-by-limited' not in stored
  copies=set(p.name for p in (tmp/'backups').iterdir())
  assert call(port,'resilience/backup',{})[0]==403
  assert call(port,'resilience/verify',{'id':backup[1]['backup_id']})[0]==403
  assert set(p.name for p in (tmp/'backups').iterdir())==copies
  assert call(port,'resilience')[0]==200
 finally:stop(proc)
print('PASS: principal denial, stored project scope, admin workspace and backup boundary, revoked grant')
