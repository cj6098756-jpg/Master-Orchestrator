import os, sqlite3, json
import resilience, runtime, threading
import awakening, collective
import genesis, vault, synapse, nexus, sentinel, evolution, enterprise, authz
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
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
 def route(self):
  parsed=urlparse(self.path);return parsed.path, parse_qs(parsed.query)
 def authorize(self,action):
  try:who=authz.resolve(self.headers.get('Authorization',''),TOKEN,REVIEWER)
  except TypeError:who=None
  if not who:self.reply(401,{'error':'Unauthorized'});return None
  if not authz.permits(who,action):self.reply(403,{'error':'Forbidden'});return None
  if action in authz.ADMIN_ACTIONS and not authz.admin(who):self.reply(403,{'error':'Forbidden'});return None
  return who
 def scope(self,who,body):
  if isinstance(body,dict) and 'project' in body and body['project'] not in who['projects']:self.reply(403,{'error':'Forbidden'});return False
  if isinstance(body,dict) and 'agent' in body and body['agent'] not in AGENTS:self.reply(400,{'error':'Invalid request or approval state'});return False
  return True
 def payload(self,who,limit):
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=limit:self.reply(413,{});return None
   body=json.loads(self.rfile.read(n))
  except (ValueError,TypeError):self.reply(400,{'error':'Invalid request or approval state'});return None
  if not self.scope(who,body):return None
  return body
 def project_scope(self,who,qs):
  if 'project' not in qs:return who['projects']
  values=qs['project']
  if len(values)!=1 or values[0] not in who['projects']:self.reply(403,{'error':'Forbidden'});return None
  return (values[0],)
 def allow_stored(self,who,body,project):
  if not isinstance(body,dict) or project is None:return True
  if project not in who['projects'] or ('project' in body and body['project']!=project):self.reply(403,{'error':'Forbidden'});return False
  return True
 def do_GET(self):
  path,qs=self.route()
  if path=='/api/collective':
   who=self.authorize('collective.snapshot')
   if who:return self.reply(200,collective.snapshot(who['projects']))
   return
  if path=='/api/awakening':
   if self.authorize('awakening.registry'):return self.reply(200,awakening.registry())
   return
  if path=='/api/runtime':
   who=self.authorize('runtime.status')
   if who:return self.reply(200,runtime.status(who['projects']))
   return
  if path=='/api/resilience':
   if self.authorize('resilience.health'):return self.reply(200,resilience.health())
   return
  return self.get_impl(path,qs)
 def get_impl(self,path,qs):
  if path=='/':return self.send(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
  if path=='/api/enterprise':
   who=self.authorize('enterprise.snapshot')
   if who:return self.reply(200,enterprise.snapshot(who['projects']))
   return
  if path=='/api/evolution':
   who=self.authorize('evolution.snapshot')
   if who:return self.reply(200,evolution.snapshot(who['projects']))
   return
  if path=='/api/sentinel':
   who=self.authorize('sentinel.snapshot')
   if who:return self.reply(200,sentinel.snapshot(who['projects']))
   return
  if path=='/api/sentinel/review-queue':
   who=self.authorize('sentinel.review-queue')
   if not who:return
   return self.reply(200,{'runs':[r for r in genesis.snapshot(who['projects'])['runs'] if r['status']=='review']})
  if path=='/api/nexus':
   who=self.authorize('nexus.snapshot')
   if who:return self.reply(200,nexus.snapshot(who['projects']))
   return
  if path=='/api/synapse':
   who=self.authorize('synapse.snapshot')
   if who:return self.reply(200,synapse.snapshot(who['projects']))
   return
  if path=='/api/vault':
   who=self.authorize('vault.snapshot')
   if not who:return
   scope=self.project_scope(who,qs)
   if scope is None:return
   return self.reply(200,vault.snapshot(scope))
  if path=='/api/genesis':
   who=self.authorize('genesis.snapshot')
   if who:return self.reply(200,genesis.snapshot(who['projects']))
   return
  if path!='/api/workspace':return self.reply(404,{})
  if not self.authorize('workspace.read'):return
  with sqlite3.connect(DB) as c:r,d=c.execute('SELECT revision,data FROM workspace WHERE id=1').fetchone()
  self.reply(200,{'revision':r,'state':json.loads(d) if d else None})
 def do_POST(self):
  with resilience.LOCK:return self.post_impl()
 def post_impl(self):
  path,_=self.route()
  if path=='/api/collective/launch':
   who=self.authorize('collective.launch')
   if not who:return
   try:
    body=self.payload(who,100000)
    if body is None:return
    return self.reply(200,collective.launch(body,AGENTS))
   except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid team or skill payload'})
  if path=='/api/runtime/configure':
   who=self.authorize('runtime.configure')
   if not who:return
   try:
    body=self.payload(who,1000)
    if body is None:return
    if not self.allow_stored(who,body,synapse.stored_project(body.get('id') if isinstance(body,dict) else None)):return
    return self.reply(200,runtime.configure(body))
   except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid fixture automation request'})
  if path.startswith('/api/resilience/'):
   action=path.rsplit('/',1)[1]
   if action not in ('backup','verify'):return self.reply(404,{})
   who=self.authorize('resilience.'+action)
   if not who:return
   try:
    body=self.payload(who,1000)
    if body is None:return
    if action=='backup':return self.reply(200,resilience.backup())
    return self.reply(200,resilience.verify(body['id']))
   except (ValueError,KeyError,TypeError,OSError,sqlite3.Error):return self.reply(400,{'error':'Maintenance request failed'})
  if path.startswith('/api/enterprise/'):
   action=path.rsplit('/',1)[1]
   if action not in ('register','launch','deliver','record'):return self.reply(404,{})
   who=self.authorize('enterprise.'+action)
   if not who:return
   try:
    body=self.payload(who,30000)
    if body is None:return
    if action=='deliver' and not self.allow_stored(who,body,genesis.stored_project(body.get('run_id') if isinstance(body,dict) else None)):return
    return self.reply(200,enterprise.launch(body,AGENTS) if action=='launch' else getattr(enterprise,action)(body))
   except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid enterprise request or state'})
  if path.startswith('/api/evolution/'):
   action=path.rsplit('/',1)[1]
   if action not in ('create','benchmark','audit','promote','rollback'):return self.reply(404,{})
   who=self.authorize('evolution.'+action)
   if not who:return
   try:
    body=self.payload(who,30000)
    if body is None:return
    if action!='create' and not self.allow_stored(who,body,evolution.stored_project(body.get('id') if isinstance(body,dict) else None)):return
    return self.reply(200,getattr(evolution,action)(body))
   except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid evolution request or state'})
  if path=='/api/sentinel/audit':
   who=self.authorize('sentinel.audit')
   if not who:return
   try:
    body=self.payload(who,30000)
    if body is None:return
    if not self.allow_stored(who,body,genesis.stored_project(body.get('id') if isinstance(body,dict) else None)):return
    return self.reply(200,sentinel.audit(body))
   except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid audit'})
  if path not in ('/api/sentinel/policy','/api/synapse/create','/api/synapse/advance','/api/synapse/control','/api/genesis/run','/api/genesis/review','/api/vault/create','/api/vault/review','/api/vault/grant','/api/vault/retrieve'):return self.reply(404,{})
  action={'/api/sentinel/policy':'sentinel.policy','/api/synapse/create':'synapse.create','/api/synapse/advance':'synapse.advance','/api/synapse/control':'synapse.control','/api/genesis/run':'genesis.run','/api/genesis/review':'genesis.review','/api/vault/create':'vault.create','/api/vault/review':'vault.review','/api/vault/grant':'vault.grant','/api/vault/retrieve':'vault.retrieve'}[path]
  who=self.authorize(action)
  if not who:return
  try:
   body=self.payload(who,30000)
   if body is None:return
   if path=='/api/sentinel/policy':return self.reply(200,sentinel.policy(body))
   if path.startswith('/api/synapse/'):
    step=path.rsplit('/',1)[1]
    if step in ('advance','control') and not self.allow_stored(who,body,synapse.stored_project(body.get('id') if isinstance(body,dict) else None)):return
    return self.reply(200,synapse.control(body) if step=='control' else getattr(synapse,step)(body,AGENTS))
   if path.startswith('/api/vault/'):
    step=path.rsplit('/',1)[1]
    if step=='review' and not self.allow_stored(who,body,vault.stored_project(body.get('id') if isinstance(body,dict) else None)):return
    result={'records':vault.retrieve(body['agent'],body['project'],body.get('query',''))} if step=='retrieve' else getattr(vault,step)(body)
    return self.reply(200,result)
   if path.endswith('/review') and not self.allow_stored(who,body,genesis.stored_project(body.get('id') if isinstance(body,dict) else None)):return
   result=genesis.run(body,AGENTS) if path.endswith('/run') else genesis.review(body)
   self.reply(200,result)
  except (ValueError,KeyError,TypeError):self.reply(400,{'error':'Invalid request or approval state'})
 def do_PUT(self):
  with resilience.LOCK:return self.put_impl()
 def put_impl(self):
  path,_=self.route()
  if path!='/api/workspace':return self.reply(404,{})
  who=self.authorize('workspace.write')
  if not who:return
  try:
   body=self.payload(who,5_000_000)
   if body is None:return
   s=body['state'];r=body['revision']
   if not isinstance(r,int) or not isinstance(s,dict) or not all(isinstance(s.get(k),dict) for k in ('tasks','agents')) or not all(isinstance(s.get(k,[]),list) for k in ('events','lab','skills')):raise ValueError()
  except (ValueError,KeyError,TypeError):return self.reply(400,{'error':'Invalid workspace'})
  with sqlite3.connect(DB) as c:
   cur=c.execute('UPDATE workspace SET revision=revision+1,data=? WHERE id=1 AND revision=?',(json.dumps(s),r))
   if cur.rowcount!=1:return self.reply(409,{'error':'Revision conflict'})
  self.reply(200,{'revision':r+1})
if __name__=='__main__':
 try:port=int(os.environ.get('CODEX_PORT','8765'))
 except ValueError:raise SystemExit('Invalid CODEX_PORT')
 if not 0<port<65536:raise SystemExit('Invalid CODEX_PORT')
 server=ThreadingHTTPServer((os.environ.get('CODEX_BIND','127.0.0.1'),port),Handler)
 resilience.recover()
 threading.Thread(target=runtime.worker,args=(AGENTS,),daemon=True).start()
 try:server.serve_forever()
 finally:runtime.STOP.set();server.server_close()
