"""Operator-controlled audit gates; separate reviewer credential, no agent self-certification."""
import sqlite3, hashlib, json, os, hmac
from pathlib import Path
import genesis
DB=Path(__file__).with_name('sentinel.sqlite3')
def conn():
 c=sqlite3.connect(DB,timeout=15);c.row_factory=sqlite3.Row;return c
def init():
 with conn() as c:
  c.executescript('CREATE TABLE IF NOT EXISTS policy(id INTEGER PRIMARY KEY, stopped INTEGER, limit_runs INTEGER, require_audit INTEGER); INSERT OR IGNORE INTO policy VALUES(1,0,100,1); CREATE TABLE IF NOT EXISTS reservations(id INTEGER PRIMARY KEY, project TEXT, agent TEXT, created TEXT); CREATE TABLE IF NOT EXISTS audits(run_id TEXT PRIMARY KEY, digest TEXT, reviewer TEXT, decision TEXT, evidence TEXT, created TEXT); CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY, action TEXT, detail TEXT, created TEXT);')
def event(c,a,d):c.execute('INSERT INTO ledger(action,detail,created) VALUES(?,?,?)',(a,d,genesis.now()))
def reserve(project,agent):
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');p=c.execute('SELECT * FROM policy').fetchone();n=c.execute('SELECT COUNT(*) FROM reservations').fetchone()[0]
  if p['stopped'] or n>=p['limit_runs']:raise ValueError('Dispatch stopped or budget exhausted')
  c.execute('INSERT INTO reservations(project,agent,created) VALUES(?,?,?)',(project,agent,genesis.now()));event(c,'dispatch.reserved',project+'/'+agent)
def digest(r):return hashlib.sha256(json.dumps([r['id'],r['project'],r['agent'],r['objective'],r['output']],ensure_ascii=False).encode()).hexdigest()
def audit(v):
 with genesis.connect() as g:r=g.execute('SELECT * FROM runs WHERE id=?',(v['id'],)).fetchone()
 if not r or r['status']!='review' or v['decision'] not in ('pass','fail') or not isinstance(v['evidence'],str) or not 10<=len(v['evidence'].strip())<=8000:raise ValueError('Invalid audit')
 with conn() as c:
  c.execute('BEGIN IMMEDIATE');c.execute('INSERT INTO audits VALUES(?,?,?,?,?,?) ON CONFLICT(run_id) DO UPDATE SET digest=excluded.digest,reviewer=excluded.reviewer,decision=excluded.decision,evidence=excluded.evidence,created=excluded.created',(r['id'],digest(r),'reviewer',v['decision'],v['evidence'],genesis.now()));event(c,'audit.'+v['decision'],r['id'])
 return {'ok':True}
def gate(id):
 with genesis.connect() as g:r=g.execute('SELECT * FROM runs WHERE id=?',(id,)).fetchone()
 with conn() as c:
  p=c.execute('SELECT * FROM policy').fetchone();a=c.execute('SELECT * FROM audits WHERE run_id=?',(id,)).fetchone()
  if p['stopped'] or not r or not a or a['decision']!='pass' or a['digest']!=digest(r):raise ValueError('Independent audit required or emergency stop active')
def policy(v):
 if type(v['stopped']) is not bool or type(v['limit_runs']) is not int or not 0<=v['limit_runs']<=100000:raise ValueError()
 with conn() as c:c.execute('UPDATE policy SET stopped=?,limit_runs=? WHERE id=1',(int(v['stopped']),v['limit_runs']));event(c,'policy.updated',json.dumps(v))
 return {'ok':True}
def snapshot(projects=None):
 with conn() as c:
  out={'policy':dict(c.execute('SELECT * FROM policy').fetchone()),'used':c.execute('SELECT COUNT(*) FROM reservations').fetchone()[0],'audits':[dict(r) for r in c.execute('SELECT * FROM audits ORDER BY created DESC LIMIT 100')],'ledger':[dict(r) for r in c.execute('SELECT * FROM ledger ORDER BY id DESC LIMIT 100')]}
 if projects is None:return out
 allowed=set(projects)
 if not allowed or any(p not in genesis.PROJECTS for p in allowed):raise ValueError('Invalid project scope')
 with genesis.connect() as g:visible={r['id'] for r in g.execute('SELECT id,project FROM runs') if r['project'] in allowed}
 kept=[]
 for row in out['ledger']:
  if str(row['action']).startswith('dispatch.'):
   if str(row['detail']).split('/',1)[0] in allowed:kept.append(row)
  elif str(row['action']).startswith('audit.'):
   if row['detail'] in visible:kept.append(row)
  else:kept.append(row)
 out['audits']=[row for row in out['audits'] if row['run_id'] in visible]
 out['ledger']=kept
 return out
