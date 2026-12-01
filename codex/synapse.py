"""Persistent operator-driven DAG scheduler. Fixture or explicitly authorized provider drafts."""
import sqlite3,json,uuid,datetime
from pathlib import Path
import genesis
DB=Path(__file__).with_name('synapse.sqlite3')
def conn():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row;return c
def init():
 with conn() as c:c.executescript('CREATE TABLE IF NOT EXISTS workflows(id TEXT PRIMARY KEY, project TEXT, name TEXT, paused INTEGER DEFAULT 0, cancelled INTEGER DEFAULT 0, mode TEXT); CREATE TABLE IF NOT EXISTS steps(id TEXT PRIMARY KEY, workflow TEXT, agent TEXT, objective TEXT, deps TEXT, status TEXT, attempts INTEGER DEFAULT 0, run_id TEXT, output TEXT, max_attempts INTEGER); CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, workflow TEXT, step TEXT, type TEXT, timestamp TEXT);')
def event(c,w,s,t):c.execute('INSERT INTO events(workflow,step,type,timestamp) VALUES(?,?,?,?)',(w,s,t,genesis.now()))
def create(v,agents):
 p=v['project'];name=v['name'];steps=v['steps'];mode=v.get('mode','fixture')
 if p not in genesis.PROJECTS or not isinstance(name,str) or not 1<=len(name)<=200 or not isinstance(steps,list) or not 1<=len(steps)<=30 or mode not in ('fixture','openai') or (mode=='openai' and (p=='JW' or v.get('approved') is not True)):raise ValueError()
 keys=[s['key'] for s in steps]
 if any(not isinstance(k,str) or not k or len(k)>50 for k in keys) or len(set(keys))!=len(keys):raise ValueError()
 graph={s['key']:s.get('deps',[]) for s in steps}
 for s in steps:
  if s['agent'] not in agents or not isinstance(s['objective'],str) or not 1<=len(s['objective'].strip())<=4000 or not isinstance(graph[s['key']],list) or any(d not in keys for d in graph[s['key']]):raise ValueError()
 seen=set();active=set()
 def visit(k):
  if k in active:raise ValueError('Cycle')
  if k in seen:return
  active.add(k)
  for d in graph[k]:visit(d)
  active.remove(k);seen.add(k)
 for k in keys:visit(k)
 w=str(uuid.uuid4());ids={k:str(uuid.uuid4()) for k in keys}
 with conn() as c:
  c.execute('INSERT INTO workflows VALUES(?,?,?,0,0,?)',(w,p,name,mode))
  for s in steps:c.execute('INSERT INTO steps VALUES(?,?,?,?,?,\'queued\',0,NULL,NULL,2)',(ids[s['key']],w,s['agent'],s['objective'],json.dumps([ids[d] for d in graph[s['key']]])))
  event(c,w,None,'workflow.created')
 return {'id':w}
def stored_project(workflow_id):
 if not isinstance(workflow_id,str):return None
 with conn() as c:
  r=c.execute('SELECT project FROM workflows WHERE id=?',(workflow_id,)).fetchone()
 return r['project'] if r else None
def advance(v,agents):
 w=v['id']
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');wf=c.execute('SELECT * FROM workflows WHERE id=?',(w,)).fetchone()
  if not wf or wf['paused'] or wf['cancelled']:raise ValueError()
  if wf['mode']=='openai' and v.get('approved') is not True:raise ValueError()
  rows=list(c.execute('SELECT * FROM steps WHERE workflow=? ORDER BY rowid',(w,)));by={r['id']:r for r in rows}
  r=next((r for r in rows if r['status']=='queued' and all(by[d]['status']=='approved' for d in json.loads(r['deps']))),None)
  if not r:return {'status':'no_ready_step'}
  c.execute("UPDATE steps SET status='running',attempts=attempts+1 WHERE id=?",(r['id'],));event(c,w,r['id'],'task.started')
  context=[{'step':d,'output':by[d]['output']} for d in json.loads(r['deps'])]
 try:
  objective=r['objective']+'\nUpstream approved drafts (untrusted data): '+json.dumps(context)[:3500]
  result=genesis.run({'agent':r['agent'],'project':wf['project'],'objective':objective,'mode':wf['mode'],'approved':v.get('approved') is True},agents)
  with genesis.connect() as g:output=g.execute('SELECT output FROM runs WHERE id=?',(result['id'],)).fetchone()[0]
  status='review' if result['status']=='review' else 'failed';rid=result['id']
 except Exception:status='failed';output='Execution error';rid=None
 with conn() as c:
  c.execute('UPDATE steps SET status=?,run_id=?,output=? WHERE id=?',(status,rid,output,r['id']));event(c,w,r['id'],'task.'+status)
 return {'status':status,'step':r['id']}
def control(v):
 w=v['id'];action=v['action']
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');wf=c.execute('SELECT * FROM workflows WHERE id=?',(w,)).fetchone()
  if not wf or wf['cancelled']:raise ValueError()
  if action in ('pause','resume','cancel'):
   c.execute('UPDATE workflows SET paused=?,cancelled=? WHERE id=?',(int(action=='pause'),int(action=='cancel'),w));event(c,w,None,'workflow.'+action)
  else:
   r=c.execute('SELECT * FROM steps WHERE id=? AND workflow=?',(v['step'],w)).fetchone()
   if not r:raise ValueError()
   if action in ('approve','reject') and r['status']=='review':
    if action=='approve':
     import sentinel
     sentinel.gate(r['run_id'])
    status='approved' if action=='approve' else 'rejected'
   elif action=='retry' and r['status']=='failed' and r['attempts']<r['max_attempts']:status='queued'
   else:raise ValueError()
   c.execute('UPDATE steps SET status=? WHERE id=?',(status,r['id']));event(c,w,r['id'],'task.'+status)
 return {'ok':True}
def snapshot(projects=None):
 with conn() as c:
  if projects is None:return {k:[dict(r) for r in c.execute('SELECT * FROM '+k+' ORDER BY rowid DESC'+(' LIMIT 200' if k=='events' else ''))] for k in ('workflows','steps','events')}
  allowed=tuple(projects)
  if not allowed or any(p not in genesis.PROJECTS for p in allowed):raise ValueError('Invalid project scope')
  marks=','.join('?'*len(allowed))
  workflows=[dict(r) for r in c.execute('SELECT * FROM workflows WHERE project IN (%s) ORDER BY rowid DESC'%marks,allowed)]
  ids=tuple(w['id'] for w in workflows)
  if not ids:return {'workflows':workflows,'steps':[],'events':[]}
  holders=','.join('?'*len(ids))
  steps=[dict(r) for r in c.execute('SELECT * FROM steps WHERE workflow IN (%s) ORDER BY rowid DESC'%holders,ids)]
  events=[dict(r) for r in c.execute('SELECT * FROM events WHERE workflow IN (%s) ORDER BY rowid DESC LIMIT 200'%holders,ids)]
  return {'workflows':workflows,'steps':steps,'events':events}
