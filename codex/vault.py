"""Server-enforced namespace access; operator is trusted, agents have no direct API credentials."""
import sqlite3, uuid, json, datetime
from pathlib import Path
DB=Path(__file__).with_name('vault.sqlite3')
PROJECTS={'RENKO-ATLAS','KILOWATT','JW','CODEX'}
RAW=(Path(__file__).with_name('index.html')).read_text().split('const raw=`',1)[1].split('`;',1)[0]
BANKS={}; AGENTS={}
for line in RAW.splitlines():
 p=line.split('|'); d=p[0]
 if d.startswith('B'):
  for i,n in enumerate(p[2].split(':',1)[1].split(';'),1): AGENTS[f'{d}-A{i:02}']=n
  for i,n in enumerate(p[3].split(':',1)[1].split(';'),1): BANKS[f'{d}.2.{i}']=n

def conn():
 c=sqlite3.connect(DB);c.row_factory=sqlite3.Row;return c

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def init():
 with conn() as c:c.executescript('''CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, root TEXT NOT NULL, version INTEGER NOT NULL, project TEXT, level TEXT, namespace TEXT, title TEXT, content TEXT, source TEXT, status TEXT, created TEXT, UNIQUE(root,version)); CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY, action TEXT, actor TEXT, record_id TEXT, created TEXT); CREATE TABLE IF NOT EXISTS grants(agent TEXT, project TEXT, namespace TEXT, PRIMARY KEY(agent,project,namespace));''')
def event(c,action,actor,r):c.execute('INSERT INTO ledger(action,actor,record_id,created) VALUES(?,?,?,?)',(action,actor,r,now()))
def validate(p,l,n):
 if p not in PROJECTS or not ((l=='L0' and n=='constitution') or (l=='L1' and n=='canonical') or (l=='L2' and n in BANKS) or (l=='L3' and n in AGENTS) or (l=='L4' and n.startswith('task:') and 5<len(n)<=100)):raise ValueError('Invalid namespace')
def create(v):
 p,l,n=(v[k] for k in ('project','level','namespace'));validate(p,l,n)
 t,b,s=(v[k] for k in ('title','content','source'))
 if not all(isinstance(x,str) and x.strip() for x in (t,b,s)) or len(t)>200 or len(b)>16000 or len(s)>1000:raise ValueError('Invalid content')
 id=str(uuid.uuid4())
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');root=id;version=1
  if v.get('previous'):
   r=c.execute('SELECT * FROM records WHERE id=?',(v['previous'],)).fetchone()
   if not r or (r['project'],r['level'],r['namespace'])!=(p,l,n) or r['version']!=c.execute('SELECT MAX(version) FROM records WHERE root=?',(r['root'],)).fetchone()[0]:raise ValueError('Invalid revision')
   root=r['root'];version=r['version']+1
  c.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?,?,?)',(id,root,version,p,l,n,t,b,s,'draft',now()));event(c,'record.created','operator',id)
 return {'id':id,'version':version}
def stored_project(record_id):
 if not isinstance(record_id,str):return None
 with conn() as c:
  r=c.execute('SELECT project FROM records WHERE id=?',(record_id,)).fetchone()
 return r['project'] if r else None
def review(v):
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM records WHERE id=?',(v['id'],)).fetchone();decision=v['decision']
  if not r or r['status']!='draft' or decision not in ('approve','reject'):raise ValueError('Invalid review')
  if decision=='approve':
   if c.execute("SELECT 1 FROM records WHERE root=? AND version>? AND status='approved'",(r['root'],r['version'])).fetchone():raise ValueError('Stale revision')
   c.execute("UPDATE records SET status='superseded' WHERE root=? AND status='approved'",(r['root'],))
  c.execute('UPDATE records SET status=? WHERE id=?',('approved' if decision=='approve' else 'rejected',r['id']));event(c,'record.'+decision,'operator',r['id'])
 return {'ok':True}
def grant(v):
 a,p,n=(v[k] for k in ('agent','project','namespace'))
 if a not in AGENTS or p not in PROJECTS or n not in BANKS or n.split('.')[0]!=a.split('-')[0] or type(v['allow']) is not bool:raise ValueError('Invalid grant')
 with conn() as c:
  if v['allow']:c.execute('INSERT OR IGNORE INTO grants VALUES(?,?,?)',(a,p,n))
  else:c.execute('DELETE FROM grants WHERE agent=? AND project=? AND namespace=?',(a,p,n))
  event(c,'grant.add' if v['allow'] else 'grant.remove','operator',f'{a}/{p}/{n}')
 return {'ok':True}
def retrieve(a,p,query=''):
 if a not in AGENTS or p not in PROJECTS:raise ValueError('Invalid scope')
 with conn() as c:
  rows=c.execute("SELECT * FROM records WHERE project=? AND status='approved' AND ((level='L3' AND namespace=?) OR (level='L2' AND namespace IN (SELECT namespace FROM grants WHERE agent=? AND project=?)) OR level IN ('L0','L1')) ORDER BY created DESC LIMIT 200",(p,a,a,p)).fetchall()
  terms=set(query.lower().split());rows=sorted(rows,key=lambda r:len(terms & set((r['title']+' '+r['content']).lower().split())),reverse=True)[:5]
  for r in rows:event(c,'memory.read',a,r['id'])
  return [{'id':r['id'],'title':r['title'],'content':r['content'][:3000],'source':r['source'],'version':r['version']} for r in rows]
def snapshot(projects=None):
 with conn() as c:
  if projects is None:
   records=[dict(r) for r in c.execute('SELECT * FROM records ORDER BY created DESC LIMIT 200')]
   grants=[dict(r) for r in c.execute('SELECT * FROM grants')]
   ledger=[dict(r) for r in c.execute('SELECT * FROM ledger ORDER BY id DESC LIMIT 100')]
  else:
   allowed=tuple(projects)
   if not allowed or any(p not in PROJECTS for p in allowed):raise ValueError('Invalid project scope')
   marks=','.join('?'*len(allowed))
   records=[dict(r) for r in c.execute(f'SELECT * FROM records WHERE project IN ({marks}) ORDER BY created DESC LIMIT 200',allowed)]
   grants=[dict(r) for r in c.execute(f'SELECT * FROM grants WHERE project IN ({marks})',allowed)]
   visible={r['id'] for r in records}
   ledger=[]
   for row in c.execute('SELECT * FROM ledger ORDER BY id DESC LIMIT 100'):
    item=dict(row)
    if str(item['action']).startswith('grant.'):
     parts=str(item['record_id']).split('/')
     if len(parts)==3 and parts[1] in allowed:ledger.append(item)
    elif item['record_id'] in visible:ledger.append(item)
  return {'banks':BANKS,'agents':AGENTS,'records':records,'grants':grants,'ledger':ledger}
