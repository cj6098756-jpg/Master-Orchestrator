"""Caller identity and project scope. Deny by default. Tokens are compared, never stored."""
import hmac, os
PROJECTS=('RENKO-ATLAS','KILOWATT','JW','CODEX')
REVIEWER_ACTIONS=frozenset({'sentinel.audit','sentinel.review-queue','evolution.audit'})
OPERATOR_ACTIONS=frozenset({
 'collective.snapshot','collective.launch','awakening.registry',
 'runtime.status','runtime.configure',
 'resilience.health','resilience.backup','resilience.verify',
 'enterprise.snapshot','enterprise.register','enterprise.launch','enterprise.deliver','enterprise.record',
 'evolution.snapshot','evolution.create','evolution.benchmark','evolution.promote','evolution.rollback',
 'sentinel.snapshot','sentinel.policy',
 'nexus.snapshot','synapse.snapshot','synapse.create','synapse.advance','synapse.control',
 'vault.snapshot','vault.create','vault.review','vault.grant','vault.retrieve',
 'genesis.snapshot','genesis.run','genesis.review',
 'workspace.read','workspace.write'})
ADMIN_ACTIONS=frozenset({'workspace.read','workspace.write','resilience.backup','resilience.verify'})

def membership():
 raw=os.environ.get('CODEX_OPERATOR_PROJECTS',','.join(PROJECTS))
 items=[]
 for part in raw.split(','):
  name=part.strip()
  if not name:continue
  if name not in PROJECTS or name in items:raise SystemExit('CODEX_OPERATOR_PROJECTS must list each known project once')
  items.append(name)
 if not items:raise SystemExit('CODEX_OPERATOR_PROJECTS must list each known project once')
 return tuple(items)

def resolve(header, token, reviewer):
 if not isinstance(header,str) or not header.startswith('Bearer '):return None
 presented=header[7:]
 if not presented:return None
 try:
  if token and hmac.compare_digest(presented, token):return {'id':'operator','role':'operator','projects':membership()}
  if reviewer and hmac.compare_digest(presented, reviewer):return {'id':'reviewer','role':'reviewer','projects':membership()}
 except TypeError:return None
 return None

def permits(principal, action):
 if not principal:return False
 if principal.get('role')=='operator':return action in OPERATOR_ACTIONS
 if principal.get('role')=='reviewer':return action in REVIEWER_ACTIONS
 return False
def admin(principal):
 return bool(principal) and principal.get('role')=='operator' and set(principal.get('projects') or ())==set(PROJECTS)
