import tempfile,pathlib,sqlite3
import resilience as r,genesis as g,synapse as s
with tempfile.TemporaryDirectory() as t:
 r.ROOT=pathlib.Path(t)
 for n in r.NAMES:
  with sqlite3.connect(r.ROOT/(n+'.sqlite3')) as c:c.execute('CREATE TABLE fixture(x)')
 g.DB=r.ROOT/'genesis.sqlite3';s.DB=r.ROOT/'synapse.sqlite3';g.init();s.init()
 with g.connect() as c:c.execute("INSERT INTO runs VALUES('r','CODEX','a','test','running','','now')")
 with s.conn() as c:c.execute("INSERT INTO steps VALUES('s','w','a','test','[]','running',1,NULL,NULL,2)")
 assert r.recover()=={'runs':1,'steps':1};assert r.recover()=={'runs':0,'steps':0}
 assert r.health()['healthy'];b=r.backup()['backup_id'];assert r.verify(b)['verified']
 (r.ROOT/'backups'/b/'workspace.sqlite3').write_bytes(b'corrupt')
 try:r.verify(b);raise AssertionError('corruption accepted')
 except ValueError:pass
 print('PASS: recovery, health, backup, verification, corruption detection')
