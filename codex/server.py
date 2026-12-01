import os, sqlite3, json, hmac, re
import resilience, runtime, threading
import awakening, collective
import genesis, vault, synapse, nexus, sentinel, evolution, enterprise
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT=Path(__file__).resolve().parent
TOKEN=os.environ.get('CODEX_TOKEN','')
if len(TOKEN)<24: raise SystemExit('Set CODEX_TOKEN to a random secret of at least 24 characters')
DB=ROOT/'workspace.sqlite3'
with sqlite3.connect(DB) as c:
 c.execute('CREATE TABLE IF NOT EXISTS workspace (id INTEGER PRIMARY KEY, revision INTEGER, data TEXT)')
 c.execute('INSERT OR IGNORE INTO workspace VALUES (1,0,NULL)')
genesis.init()
collective.init()
vault.init()
synapse.init()
sentinel.init()
evolution.init()
enterprise.init()
runtime.init()
REVIEWER=os.environ.get("CODEX_REVIEWER_TOKEN", "")
if REVIEWER and (len(REVIEWER)<24 or REVIEWER==TOKEN):raise SystemExit("Reviewer token must be distinct and at least 24 characters")
raw=(ROOT/'index.html').read_text().split('const raw=`',1)[1].split('`;',1)[0]
AGENTS={}
for line in raw.splitlines():
 parts=line.split('|');dep=parts[0]
 if dep.startswith('B'):
  for i,role in enumerate(parts[2].split(':',1)[1].split(';'),1):AGENTS[f'{dep}-A{i:02}']=role
class Handler(BaseHTTPRequestHandler):
 def send(self,status,data,kind='application/json'):
  self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
 def reply(self,status,obj):self.send(status,json.dumps(obj).encode())
 def auth(self):
  if not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+TOKEN):self.reply(401,{'error':'Unauthorized'});return False
  return True
 def do_GET(self):
  if self.path=="/api/collective":
   if self.auth():return self.reply(200,collective.snapshot())
   return
  if self.path=='/api/awakening':
   if self.auth():return self.reply(200,awakening.registry())
   return
  if self.path=='/api/runtime':
   if self.auth():return self.reply(200,runtime.status())
   return
  if self.path=='/api/resilience':
   if self.auth():return self.reply(200,resilience.health())
   return
  return self.get_impl()
 def get_impl(self):
  if self.path=='/':return self.send(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
  if self.path=='/api/enterprise':
   if self.auth():return self.reply(200,enterprise.snapshot())
   return
  if self.path=='/api/evolution':
   if self.auth():return self.reply(200,evolution.snapshot())
   return
  if self.path=='/api/sentinel':
   if self.auth():return self.reply(200,sentinel.snapshot())
   return
  if self.path=='/api/sentinel/review-queue':
   if not REVIEWER or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+REVIEWER):return self.reply(401,{})
   return self.reply(200,{'runs':[r for r in genesis.snapshot()['runs'] if r['status']=='review']})
  if self.path=='/api/nexus':
   if self.auth():return self.reply(200,nexus.snapshot())
   return
  if self.path=='/api/synapse':
   if self.auth():return self.reply(200,synapse.snapshot())
   return
  if self.path=='/api/vault':
   if self.auth():return self.reply(200,vault.snapshot())
   return
  if self.path=='/api/genesis':
   if self.auth():return self.reply(200,genesis.snapshot())
   return
  if self.path!='/api/workspace':return self.reply(404,{})
  if not self.auth():return
  with sqlite3.connect(DB) as c:r,d=c.execute('SELECT revision,data FROM workspace WHERE id=1').fetchone()
  self.reply(200,{'revision':r,'state':json.loads(d) if d else None})
 def do_POST(self):
  with resilience.LOCK:return self.post_impl()
 def post_impl(self):
  if self.path=="/api/collective/launch":
   if not self.auth():return
   try:
    n=int(self.headers.get("Content-Length","0"))
    if not 0<n<=100000:return self.reply(413,{})
    return self.reply(200,collective.launch(json.loads(self.rfile.read(n)),AGENTS))
   except (ValueError,KeyError,TypeError):return self.reply(400,{"error":"Invalid team or skill payload"})
  if self.path=="/api/runtime/configure":
   if not self.auth():return
   try:
    n=int(self.headers.get("Content-Length","0"))
    if not 0<n<=1000:return self.reply(413,{})
    return self.reply(200,runtime.configure(json.loads(self.rfile.read(n))))
   except (ValueError,KeyError,TypeError):return self.reply(400,{"error":"Invalid fixture automation request"})
  if self.path.startswith("/api/resilience/"):
   if not self.auth():return
   try:
    n=int(self.headers.get("Content-Length","0"))
    if not 0<n<=1000:return self.reply(413,{})
    v=json.loads(self.rfile.read(n))
    if self.path.endswith("/backup"):return self.reply(200,resilience.backup())
    if self.path.endswith("/verify"):return self.reply(200,resilience.verify(v["id"]))
    return self.reply(404,{})
   except (ValueError,KeyError,TypeError,OSError,sqlite3.Error):return self.reply(400,{"error":"Maintenance request failed"})
  if self.path.startswith('/api/enterprise/'):
   if not self.auth():return
   action=self.path.rsplit('/',1)[1]
   if action not in ('register','launch','deliver','record'):return self.reply(404,{})
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=30000:return self.reply(413,{})
    v=json.loads(self.rfile.read(n))
    return self.reply(200,enterprise.launch(v,AGENTS) if action=='launch' else getattr(enterprise,action)(v))
   except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid enterprise request or state'})
  if self.path.startswith('/api/evolution/'):
   action=self.path.rsplit('/',1)[1]
   if action not in ('create','benchmark','audit','promote','rollback'):return self.reply(404,{})
   if action=='audit':
    if not REVIEWER or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+REVIEWER):return self.reply(401,{})
   elif not self.auth():return
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=30000:return self.reply(413,{})
    return self.reply(200,getattr(evolution,action)(json.loads(self.rfile.read(n))))
   except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid evolution request or state'})
  if self.path=='/api/sentinel/audit':
   if not REVIEWER or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+REVIEWER):return self.reply(401,{})
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=30000:return self.reply(413,{})
    return self.reply(200,sentinel.audit(json.loads(self.rfile.read(n))))
   except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid audit'})
  if self.path not in ('/api/sentinel/policy','/api/synapse/create','/api/synapse/advance','/api/synapse/control','/api/genesis/run','/api/genesis/review','/api/vault/create','/api/vault/review','/api/vault/grant','/api/vault/retrieve'):return self.reply(404,{})
  if not self.auth():return
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=30000:return self.reply(413,{})
   v=json.loads(self.rfile.read(n))
   if self.path=='/api/sentinel/policy':return self.reply(200,sentinel.policy(v))
   if self.path.startswith('/api/synapse/'):
    action=self.path.rsplit('/',1)[1];return self.reply(200,synapse.control(v) if action=='control' else getattr(synapse,action)(v,AGENTS))
   if self.path.startswith('/api/vault/'):
    action=self.path.rsplit('/',1)[1];result={'records':vault.retrieve(v['agent'],v['project'],v.get('query',''))} if action=='retrieve' else getattr(vault,action)(v)
    return self.reply(200,result)
   result=genesis.run(v,AGENTS) if self.path.endswith('/run') else genesis.review(v)
   self.reply(200,result)
  except (ValueError,KeyError,TypeError):self.reply(400,{'error':'Invalid request or approval state'})
 def do_PUT(self):
  with resilience.LOCK:return self.put_impl()
 def put_impl(self):
  if self.path!='/api/workspace':return self.reply(404,{})
  if not self.auth():return
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=5_000_000:return self.reply(413,{})
   v=json.loads(self.rfile.read(n));s=v['state'];r=v['revision']
   if not isinstance(r,int) or not isinstance(s,dict) or not all(isinstance(s.get(k),dict) for k in ('tasks','agents')) or not all(isinstance(s.get(k,[]),list) for k in ('events','lab','skills')):raise ValueError()
  except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid workspace'})
  with sqlite3.connect(DB) as c:
   cur=c.execute('UPDATE workspace SET revision=revision+1,data=? WHERE id=1 AND revision=?',(json.dumps(s),r))
   if cur.rowcount!=1:return self.reply(409,{'error':'Revision conflict'})
  self.reply(200,{'revision':r+1})
if __name__=='__main__':
 server=ThreadingHTTPServer((os.environ.get('CODEX_BIND','127.0.0.1'),8765),Handler)
 resilience.recover()
 threading.Thread(target=runtime.worker,args=(AGENTS,),daemon=True).start()
 try:server.serve_forever()
 finally:runtime.STOP.set();server.server_close()
