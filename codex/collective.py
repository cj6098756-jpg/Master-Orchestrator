"""Bounded parallel deterministic teams; approved results only enter synthesis."""
import json, uuid, sqlite3
from concurrent.futures import ThreadPoolExecutor
import genesis, awakening, sentinel

def init():
 with genesis.connect() as c:
  c.execute('CREATE TABLE IF NOT EXISTS teams(id TEXT PRIMARY KEY, project TEXT, objective TEXT, members TEXT, created TEXT)')

def launch(v, agents):
 p=v['project']; objective=v['objective']; jobs=v['members']
 if p not in genesis.PROJECTS or not isinstance(objective,str) or not 1<=len(objective.strip())<=2000 or not isinstance(jobs,list) or not 2<=len(jobs)<=4: raise ValueError('Invalid team')
 for j in jobs:
  awakening.execute(j['agent'],j['skill'],j['payload']) # validate before dispatch
 if len({j['agent'] for j in jobs})!=len(jobs):raise ValueError('Distinct specialists required')
 tid=str(uuid.uuid4())
 with genesis.connect() as c:c.execute('INSERT INTO teams VALUES(?,?,?,?,?)',(tid,p,objective,'[]',genesis.now()))
 def work(j):
  try:return {**genesis.run({**j,'project':p,'objective':objective,'mode':'skill'},agents),'agent':j['agent'],'skill':j['skill']}
  except (ValueError,KeyError,TypeError):return {'agent':j['agent'],'skill':j['skill'],'status':'blocked'}
 with ThreadPoolExecutor(max_workers=4) as pool:
  members=list(pool.map(work,jobs))
 with genesis.connect() as c:c.execute('UPDATE teams SET members=? WHERE id=?',(json.dumps(members),tid))
 return inspect(tid)

def inspect(tid):
 with genesis.connect() as c:
  t=c.execute('SELECT * FROM teams WHERE id=?',(tid,)).fetchone()
  if not t:raise ValueError('Unknown team')
  t=dict(t); members=json.loads(t['members']); approved=[]
  for m in members:
   if not m.get('id'):continue
   r=c.execute('SELECT * FROM runs WHERE id=?',(m['id'],)).fetchone()
   if not r or r['project']!=t['project']:continue
   m['status']=r['status']
   if r['status']=='human-approved':
    try:sentinel.gate(r['id'])
    except ValueError:continue
    approved.append({'run_id':r['id'],'agent':r['agent'],'skill':m['skill'],'result':json.loads(r['output'])['result']})
  conflicts=[]
  for i,a in enumerate(approved):
   for b in approved[i+1:]:
    if a['skill']==b['skill'] and a['result']!=b['result']:conflicts.append([a['run_id'],b['run_id']])
  return {**t,'members':members,'approved_findings':approved,'differences':conflicts,'ready_for_synthesis':len(members)>=2 and len(approved)==len(members) and not conflicts,'note':'Differences may reflect different inputs; human reconciliation required. Findings bundle is not an independently verified synthesis.'}

def snapshot(projects=None):
 with genesis.connect() as c:ids=[r[0] for r in c.execute('SELECT id FROM teams ORDER BY created DESC LIMIT 30')]
 teams=[inspect(i) for i in ids]
 if projects is not None:
  allowed=set(projects)
  if not allowed or any(p not in genesis.PROJECTS for p in allowed):raise ValueError('Invalid project scope')
  teams=[t for t in teams if t['project'] in allowed]
 return {'teams':teams}
