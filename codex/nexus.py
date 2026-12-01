"""Read-only, metadata-only spatial telemetry for the trusted operator."""
import genesis, vault, synapse

def snapshot(projects=None):
 allowed=None if projects is None else set(projects)
 if allowed is not None and (not allowed or any(p not in genesis.PROJECTS for p in allowed)):raise ValueError('Invalid project scope')
 with synapse.conn() as c:
  workflows=[dict(r) for r in c.execute('SELECT id,project,name,mode,paused,cancelled FROM workflows ORDER BY rowid DESC LIMIT 50')]
  if allowed is not None:workflows=[w for w in workflows if w['project'] in allowed]
  ids={w['id'] for w in workflows}
  steps=[dict(r) for r in c.execute('SELECT id,workflow,agent,deps,status,attempts FROM steps') if r['workflow'] in ids]
  events=[dict(r) for r in c.execute('SELECT * FROM events ORDER BY seq DESC LIMIT 200') if r['workflow'] in ids]
 with vault.conn() as c:
  banks=[dict(r) for r in c.execute("SELECT project,namespace,status,count(*) AS count FROM records WHERE level='L2' GROUP BY project,namespace,status")]
  if allowed is not None:banks=[b for b in banks if b['project'] in allowed]
 with genesis.connect() as c:
  runs=[dict(r) for r in c.execute('SELECT id,project,agent,status,created FROM runs ORDER BY rowid DESC LIMIT 100')]
  if allowed is not None:runs=[r for r in runs if r['project'] in allowed]
 return dict(workflows=workflows,steps=steps,events=events,banks=banks,runs=runs,as_of=genesis.now())
