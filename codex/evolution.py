"""Controlled capability lifecycle. Registration is not executable deployment."""
import sqlite3,json,uuid,hashlib,math
from pathlib import Path
import genesis,sentinel
DB=Path(__file__).with_name('evolution.sqlite3')
def conn():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row;return c
def init():
 with conn() as c:c.executescript('CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY, project TEXT, name TEXT, deficiency TEXT, version TEXT, deps TEXT, status TEXT, benchmark TEXT, audit TEXT, created TEXT); CREATE TABLE IF NOT EXISTS ledger(seq INTEGER PRIMARY KEY, candidate TEXT, action TEXT, detail TEXT, created TEXT);')
def event(c,i,a,d=''):c.execute('INSERT INTO ledger(candidate,action,detail,created) VALUES(?,?,?,?)',(i,a,d,genesis.now()))
def text(v,k,n=4000):
 s=v[k]
 if not isinstance(s,str) or not 1<=len(s.strip())<=n:raise ValueError(k)
 return s.strip()
def create(v):
 p=v['project'];name=text(v,'name',200); deficiency=text(v,'deficiency');version=text(v,'version',40);deps=v.get('deps',[])
 if p not in genesis.PROJECTS or not isinstance(deps,list) or len(deps)>30 or any(not isinstance(d,str) for d in deps):raise ValueError('Invalid scope')
 i=str(uuid.uuid4())
 with conn() as c:
  c.execute('BEGIN IMMEDIATE')
  for d in deps:
   r=c.execute('SELECT * FROM candidates WHERE id=?',(d,)).fetchone()
   if not r or r['project']!=p or r['status']!='approved':raise ValueError('Dependency not approved in project')
  c.execute('INSERT INTO candidates VALUES(?,?,?,?,?,?,?,?,?,?)',(i,p,name,deficiency,version,json.dumps(deps),'candidate',None,None,genesis.now()));event(c,i,'candidate.created')
 return {'id':i}
def stored_project(candidate_id):
 if not isinstance(candidate_id,str):return None
 with conn() as c:
  r=c.execute('SELECT project FROM candidates WHERE id=?',(candidate_id,)).fetchone()
 return r['project'] if r else None
def benchmark(v):
 i=v['id'];cases=v['cases'];evidence=text(v,'evidence');artifact=text(v,'artifact');threshold=v.get('min_gain',0.05)
 if not isinstance(cases,list) or not 3<=len(cases)<=100 or type(threshold) not in (int,float) or not math.isfinite(threshold) or not 0<=threshold<=1:raise ValueError('Invalid benchmark')
 for row in cases:
  if not isinstance(row,dict) or any(type(row[k]) not in (int,float) or not math.isfinite(row[k]) or not 0<=row[k]<=1 for k in ('baseline','candidate')):raise ValueError('Scores must be 0–1')
 b=sum(r['baseline'] for r in cases)/len(cases);n=sum(r['candidate'] for r in cases)/len(cases)
 result={'cases':cases,'baseline':b,'candidate':n,'gain':n-b,'min_gain':threshold,'passed':n-b+1e-12>=threshold and all(r['candidate']>=r['baseline'] for r in cases),'evidence':evidence,'artifact':artifact,'method':'operator-supplied paired scores; not independent execution'}
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM candidates WHERE id=?',(i,)).fetchone()
  if not r or r['status'] not in ('candidate','failed','benchmarked','audited'):raise ValueError('Invalid state')
  c.execute('UPDATE candidates SET benchmark=?,audit=NULL,status=? WHERE id=?',(json.dumps(result,sort_keys=True),'benchmarked' if result['passed'] else 'failed',i));event(c,i,'benchmark.recorded',json.dumps(result))
 return result
def digest(r):return hashlib.sha256(json.dumps([r[k] for k in ('id','project','name','deficiency','version','deps','benchmark')]).encode()).hexdigest()
def audit(v):
 i=v['id'];e=text(v,'evidence');decision=v['decision']
 if decision not in ('pass','fail'):raise ValueError()
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM candidates WHERE id=?',(i,)).fetchone()
  if not r or r['status']!='benchmarked':raise ValueError('Passing benchmark required')
  a={'digest':digest(r),'evidence':e,'decision':decision,'reviewer':'reviewer'};c.execute('UPDATE candidates SET audit=?,status=? WHERE id=?',(json.dumps(a),'audited' if decision=='pass' else 'failed',i));event(c,i,'audit.'+decision,e)
 return {'ok':True}
def promote(v):
 i=v['id'];reason=text(v,'reason')
 # Hold policy lock through registry transition; no executable code is installed.
 with sentinel.conn() as s:
  s.execute('BEGIN IMMEDIATE')
  if s.execute('SELECT stopped FROM policy').fetchone()[0]:raise ValueError('Emergency stop')
  with conn() as c:
   c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM candidates WHERE id=?',(i,)).fetchone()
   if not r or r['status']!='audited' or json.loads(r['audit'])['digest']!=digest(r):raise ValueError('Audit required')
   for d in json.loads(r['deps']):
    if c.execute('SELECT status FROM candidates WHERE id=?',(d,)).fetchone()[0]!='approved':raise ValueError('Dependency unavailable')
   c.execute("UPDATE candidates SET status='approved' WHERE id=?",(i,));event(c,i,'registry.approved',reason)
 return {'status':'approved'}
def rollback(v):
 i=v['id'];reason=text(v,'reason')
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT status FROM candidates WHERE id=?',(i,)).fetchone()
  if not r or r[0]!='approved':raise ValueError('Not approved')
  pending=[i];seen=set()
  while pending:
   d=pending.pop()
   if d in seen:continue
   seen.add(d);c.execute("UPDATE candidates SET status='withdrawn' WHERE id=?",(d,));event(c,d,'registry.withdrawn',reason)
   pending.extend(r['id'] for r in c.execute("SELECT id,deps FROM candidates WHERE status='approved'") if d in json.loads(r['deps']))
 return {'withdrawn':sorted(seen)}
def snapshot(projects=None):
 with conn() as c:
  candidates=[dict(r) for r in c.execute('SELECT * FROM candidates ORDER BY created DESC')]
  ledger=[dict(r) for r in c.execute('SELECT * FROM ledger ORDER BY seq DESC LIMIT 200')]
  if projects is not None:
   allowed=set(projects)
   if not allowed or any(p not in genesis.PROJECTS for p in allowed):raise ValueError('Invalid project scope')
   candidates=[r for r in candidates if r['project'] in allowed]
   visible={r['id'] for r in candidates}
   ledger=[r for r in ledger if r['candidate'] in visible]
  return {'candidates':candidates,'ledger':ledger}
