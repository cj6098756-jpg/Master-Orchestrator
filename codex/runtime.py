"""Opt-in fixture-only background scheduling; single process, shared mutation lock."""
import threading, sqlite3, time
import synapse, sentinel, resilience
from pathlib import Path
DB=Path(__file__).with_name('synapse.sqlite3')
STOP=threading.Event()
def init():
 with sqlite3.connect(DB) as c:c.execute('CREATE TABLE IF NOT EXISTS automation(workflow TEXT PRIMARY KEY, enabled INTEGER NOT NULL)')
def configure(v):
 if type(v['enabled']) is not bool:raise ValueError()
 with synapse.conn() as c:
  w=c.execute('SELECT * FROM workflows WHERE id=?',(v['id'],)).fetchone()
  if not w or w['mode']!='fixture' or w['cancelled']:raise ValueError('Only fixture workflows eligible')
  c.execute('INSERT INTO automation VALUES(?,?) ON CONFLICT(workflow) DO UPDATE SET enabled=excluded.enabled',(v['id'],int(v['enabled'])))
 return {'ok':True}
def tick(agents):
 with resilience.LOCK:
  p=sentinel.snapshot()
  if p['policy']['stopped'] or p['used']>=p['policy']['limit_runs']:return None
  with synapse.conn() as c:
   rows=c.execute("SELECT w.id FROM workflows w JOIN automation a ON a.workflow=w.id WHERE a.enabled=1 AND w.mode='fixture' AND w.paused=0 AND w.cancelled=0 ORDER BY w.rowid").fetchall()
  for w in rows:
   result=synapse.advance({'id':w[0]},agents)
   if result['status']!='no_ready_step':return result
 return None
def status(projects=None):
 with synapse.conn() as c:
  enabled=[r[0] for r in c.execute('SELECT workflow FROM automation WHERE enabled=1')]
  counts={r[0]:r[1] for r in c.execute('SELECT status,count(*) FROM steps GROUP BY status')}
  if projects is not None:
   allowed=set(projects)
   owned={r['id'] for r in c.execute('SELECT id,project FROM workflows') if r['project'] in allowed}
   enabled=[i for i in enabled if i in owned]
   counts={}
   for status,project in c.execute('SELECT s.status,w.project FROM steps s JOIN workflows w ON w.id=s.workflow'):
    if project in allowed:counts[status]=counts.get(status,0)+1
 return {'enabled_workflows':enabled,'step_counts':counts,'worker':dict(STATE),'mode':'fixture only'}
STATE={'running':False,'last_tick':None,'last_error':None}
def worker(agents):
 STATE['running']=True
 try:
  while not STOP.wait(2):
   try:tick(agents);STATE['last_error']=None
   except Exception:STATE['last_error']='Scheduler error; inspect server records'
   STATE['last_tick']=time.time()
 finally:STATE['running']=False
