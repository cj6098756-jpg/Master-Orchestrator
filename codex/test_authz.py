import json, os, socket, subprocess, sys, tempfile, shutil, time, urllib.error, urllib.request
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
 finally:stop(proc)
print('PASS: principal denial, project scope, forged agent, forged project, revoked grant')
