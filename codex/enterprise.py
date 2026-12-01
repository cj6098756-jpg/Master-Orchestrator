"""Local enterprise registry. No external connector execution is implemented."""
import sqlite3,json,uuid,hashlib,decimal
from pathlib import Path
import genesis,sentinel,synapse
DB=Path(__file__).with_name('enterprise.sqlite3')
TEMPLATES={'RENKO-ATLAS':('Mathematical research',['B02-A01','B08-A01','B07-A01']),'KILOWATT':('Research publication',['B02-A01','B03-A03','B08-A02']),'JW':('Estimate draft review',['B05-A01','B08-A05']),'CODEX':('Capability review',['B10-A01','B10-A09','B08-A05'])}
def conn():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row;return c
def init():
 with conn() as c:c.executescript('CREATE TABLE IF NOT EXISTS connectors(id TEXT PRIMARY KEY,project TEXT,name TEXT,scope TEXT); CREATE TABLE IF NOT EXISTS artifacts(id TEXT PRIMARY KEY,project TEXT,run_id TEXT UNIQUE,content TEXT,digest TEXT,created TEXT); CREATE TABLE IF NOT EXISTS economics(id TEXT PRIMARY KEY,project TEXT,label TEXT,cost_cents INTEGER,value_cents INTEGER,created TEXT); CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY,action TEXT,project TEXT,detail TEXT,created TEXT);')
def event(c,a,p,d):c.execute('INSERT INTO ledger(action,project,detail,created) VALUES(?,?,?,?)',(a,p,d,genesis.now()))
def text(v,n=200):
 if not isinstance(v,str) or not 1<=len(v.strip())<=n:raise ValueError('Invalid text')
 return v.strip()
def project(v):
 p=v['project']
 if p not in TEMPLATES:raise ValueError('Unknown project')
 return p
def register(v):
 p=project(v);i=str(uuid.uuid4())
 with conn() as c:c.execute('INSERT INTO connectors VALUES(?,?,?,?)',(i,p,text(v['name']),text(v['scope'],1000)));event(c,'connector.registered',p,i)
 return {'id':i,'status':'unconnected'}
def launch(v,agents):
 p=project(v);name,roles=TEMPLATES[p];objective=text(v['objective'],2000)
 if sentinel.snapshot()['policy']['stopped']:raise ValueError('Stopped')
 steps=[{'key':str(i),'agent':a,'objective':objective+' | '+agents[a],'deps':[str(i-1)] if i else []} for i,a in enumerate(roles)]
 result=synapse.create({'project':p,'name':name,'mode':'fixture','steps':steps},agents)
 with conn() as c:event(c,'workflow.created',p,result['id'])
 return result
def deliver(v):
 p=project(v)
 with genesis.connect() as g:r=g.execute('SELECT * FROM runs WHERE id=?',(v['run_id'],)).fetchone()
 if not r or r['project']!=p or r['status']!='human-approved':raise ValueError('Approved project run required')
 sentinel.gate(r['id']);i=str(uuid.uuid4());digest=hashlib.sha256(r['output'].encode()).hexdigest()
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');old=c.execute('SELECT id FROM artifacts WHERE run_id=?',(r['id'],)).fetchone()
  if old:return {'id':old['id'],'duplicate':True}
  c.execute('INSERT INTO artifacts VALUES(?,?,?,?,?,?)',(i,p,r['id'],r['output'],digest,genesis.now()));event(c,'artifact.registered',p,i)
 return {'id':i}
def record(v):
 p=project(v);i=str(uuid.uuid4());nums=[v[k] for k in ('cost_cents','value_cents')]
 if any(type(n) is not int or not 0<=n<=10**12 for n in nums):raise ValueError('Integer cents required')
 with conn() as c:c.execute('INSERT INTO economics VALUES(?,?,?,?,?,?)',(i,p,text(v['label']),*nums,genesis.now()));event(c,'economics.recorded',p,i)
 return {'id':i}
def snapshot(projects=None):
 with conn() as c:
  out={k:[dict(r) for r in c.execute('SELECT * FROM '+k+' ORDER BY rowid DESC LIMIT 200')] for k in ('connectors','artifacts','economics','ledger')}
  out['totals']=[dict(r) for r in c.execute('SELECT project,SUM(cost_cents) cost_cents,SUM(value_cents) value_cents,SUM(value_cents-cost_cents) net_estimate_cents FROM economics GROUP BY project')]
 if projects is not None:
  allowed=set(projects)
  if not allowed or any(p not in TEMPLATES for p in allowed):raise ValueError('Invalid project scope')
  for key in ('connectors','artifacts','economics','ledger','totals'):out[key]=[r for r in out[key] if r['project'] in allowed]
 return out
