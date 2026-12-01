"""Local maintenance: consistent snapshots require serialized API writes."""
import sqlite3, pathlib, datetime, uuid, hashlib, json, threading, os
ROOT=pathlib.Path(__file__).resolve().parent
NAMES=('workspace','genesis','vault','synapse','sentinel','evolution','enterprise')
LOCK=threading.RLock()
def health():
 results={}
 for name in NAMES:
  p=ROOT/(name+'.sqlite3')
  try:
   with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=3) as c: results[name]=c.execute('PRAGMA quick_check').fetchone()[0]
  except sqlite3.Error:results[name]='unavailable'
 return {'healthy':all(v=='ok' for v in results.values()),'databases':results,'timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat()}
def backup():
 with LOCK:
  if not health()['healthy']:raise ValueError('Database health check failed')
  dest=ROOT/'backups'/uuid.uuid4().hex;dest.mkdir(parents=True,mode=0o700)
  manifest={}
  for name in NAMES:
   filename=name+'.sqlite3';p=dest/filename
   with sqlite3.connect(ROOT/filename) as src,sqlite3.connect(p) as out:src.backup(out)
   os.chmod(p,0o600);manifest[filename]=hashlib.sha256(p.read_bytes()).hexdigest()
  (dest/'manifest.json').write_text(json.dumps(manifest));return {'backup_id':dest.name,'files':len(manifest)}
def verify(id):
 if not isinstance(id,str) or len(id)!=32 or any(c not in '0123456789abcdef' for c in id):raise ValueError('Invalid backup ID')
 dest=ROOT/'backups'/id
 try:
  manifest=json.loads((dest/'manifest.json').read_text());assert set(manifest)=={n+'.sqlite3' for n in NAMES}
  for f,digest in manifest.items():
   p=dest/f
   if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise ValueError('Digest mismatch')
   with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True) as c:
    if c.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('Integrity check failed')
 except (OSError,AssertionError,sqlite3.Error) as e:raise ValueError('Invalid backup') from e
 return {'backup_id':id,'verified':True}
def recover():
 import genesis,synapse
 # Only called at exclusive server startup; never automatically replay external requests.
 with genesis.connect() as c:
  rows=c.execute("SELECT id FROM runs WHERE status='running'").fetchall()
  for r in rows:
   c.execute("UPDATE runs SET status='failed',output='Interrupted; outcome unknown' WHERE id=?",(r[0],));genesis.event(c,r[0],'task.interrupted')
 with synapse.conn() as c:
  steps=c.execute("SELECT id,workflow FROM steps WHERE status='running'").fetchall()
  for r in steps:
   c.execute("UPDATE steps SET status='failed',attempts=max_attempts,output='Interrupted; manual reconciliation required' WHERE id=?",(r[0],));synapse.event(c,r[1],r[0],'task.interrupted')
 return {'runs':len(rows),'steps':len(steps)}
