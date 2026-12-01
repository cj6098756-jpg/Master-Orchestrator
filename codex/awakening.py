"""Versioned role contracts and bounded deterministic skills; no arbitrary code execution."""
import json, hashlib, re
from decimal import Decimal, InvalidOperation
import vault
VERSION='2.1.0'
DUTIES=[
['Decompose objectives into measurable deliverables and prerequisites','Match tasks to registered capabilities and constraints','Identify dependency edges and cycles','Estimate resource needs and scheduling conflicts','Compare recorded progress against milestones','Identify blockers and propose escalation recipients'],
['Propose source search queries; never claim to have searched','Extract claims and exact source references from supplied documents','Assess supplied source provenance and missing corroboration','Classify evidence by claim, type and uncertainty','Synthesize supplied literature with traceable citations','Identify changes between supplied dated observations'],
['Identify recurring patterns and counterexamples','Map entities and typed relationships','Derive conditional inferences from evidence','Form testable hypotheses and falsifiers','Identify incompatible claims and unresolved conflicts','Compare scenarios with explicit assumptions'],
['Translate objectives into testable requirements','Design interfaces and component boundaries','Draft code and explain its tests; do not execute it','Specify integration contracts and failure handling','Design reproducible test cases and expected results','Draft deployment and rollback plans; do not deploy','Identify bottlenecks and propose measured optimizations'],
['Plan workflow steps and completion evidence','Normalize supplied records without inventing fields','Propose schedules and flag conflicts','Draft communications without sending','Compare task records and identify discrepancies','Classify exceptions and propose recovery'],
['Classify supplied transactions with uncertainty','Calculate cash inflows and outflows from supplied figures','Analyze supplied market observations without claiming live prices','Identify exposures and stress scenarios','Reconcile supplied accounting records','Build conditional forecasts with explicit assumptions'],
['Prepare source-linked knowledge records','Propose search terms and metadata','Define entities and taxonomy relationships','Compare versions and document changes','Identify relevant supplied knowledge and gaps','Propose retention and archival classifications'],
['Check supplied calculations and invariants','Compare claims against supplied evidence','Compare outputs against supplied requirements','Propose adversarial tests without executing attacks','Inspect output against acceptance criteria','Independently compare supplied records and flag differences'],
['Propose identity mappings without issuing credentials','Evaluate proposed access against supplied policies','Review supplied access logs for anomalies','Identify unusual patterns in supplied events','Check proposed namespace boundaries','Draft recovery procedures and verification steps'],
['Inventory observed capabilities','Identify evidenced capability gaps','Propose reusable skills for documented gaps','Compare supplied technology options','Extract reusable knowledge with provenance','Draft bounded skill specifications','Design feature interfaces and acceptance criteria','Design isolated experiments and controls','Compare paired benchmark results','Compose compatible skills into candidate workflows','Plan integration and rollback without deployment','Inspect learning evidence for regressions and leakage']]
SKILLS={'text_metrics':{'description':'Count characters, words and lines in supplied text'},'cash_flow':{'description':'Sum supplied decimal inflows and outflows'},'paired_benchmark':{'description':'Compare paired scores and count regressions'},'dependency_check':{'description':'Check a supplied dependency graph for cycles and unknown nodes'}}
ASSIGN={'B01-A03':['dependency_check'],'B02-A02':['text_metrics'],'B06-A02':['cash_flow'],'B08-A01':['cash_flow','paired_benchmark'],'B10-A09':['paired_benchmark'],'B04-A05':['dependency_check']}
def contract(agent):
 if agent not in vault.AGENTS:raise ValueError('Unknown agent')
 d,a=agent.split('-'); duty=DUTIES[int(d[1:])-1][int(a[1:])-1]
 return {'id':agent,'version':VERSION,'role':vault.AGENTS[agent],'instructions':duty,'input':'Objective and explicitly granted approved memory; optional structured skill payload','output':{'summary':'string','findings':'array of strings','evidence':'array of strings','unknowns':'array of strings','next_actions':'array of strings'},'skills':ASSIGN.get(agent,[]),'tools':[],'memory':'VAULT approved project-scoped grants','authority':'Draft only; no external actions or self-approval','max_output_tokens':1200,'acceptance':'Schema valid; evidence and unknowns explicitly identified; independent review required'}
def registry():return {'version':VERSION,'agents':[contract(a) for a in vault.AGENTS],'skills':SKILLS}
def validate_output(out):
 v=json.loads(out); fields=contract('B01-A01')['output']
 if not isinstance(v,dict) or set(v)!=set(fields):raise ValueError('Invalid output fields')
 for k,t in fields.items():
  x=v[k]
  if t=='string' and (not isinstance(x,str) or not x.strip()):raise ValueError('Invalid summary')
  if t!='string' and (not isinstance(x,list) or len(x)>100 or any(not isinstance(i,str) for i in x)):raise ValueError('Invalid list')
 return v
def numbers(xs):
 if not isinstance(xs,list) or len(xs)>1000:raise ValueError('Invalid numbers')
 try:r=[Decimal(str(x)) for x in xs]
 except InvalidOperation:raise ValueError('Invalid number')
 if any(not x.is_finite() or abs(x)>Decimal('1e12') for x in r):raise ValueError('Invalid magnitude')
 return r
def execute(agent,skill,p):
 if skill not in contract(agent)['skills'] or not isinstance(p,dict):raise ValueError('Skill not authorized')
 if skill=='text_metrics':
  t=p['text'];
  if not isinstance(t,str) or len(t)>20000:raise ValueError('Invalid text')
  return {'characters':len(t),'words':len(t.split()),'lines':len(t.splitlines())}
 if skill=='cash_flow':
  a,b=numbers(p['inflows']),numbers(p['outflows'])
  if any(x<0 for x in a+b):raise ValueError('Use positive magnitudes')
  return {'inflows':str(sum(a)),'outflows':str(sum(b)),'net':str(sum(a)-sum(b))}
 if skill=='paired_benchmark':
  a,b=numbers(p['baseline']),numbers(p['candidate'])
  if not a or len(a)!=len(b) or any(x<0 or x>100 for x in a+b):raise ValueError('Invalid scores')
  return {'mean_improvement':str(sum(y-x for x,y in zip(a,b))/len(a)),'regressions':sum(y<x for x,y in zip(a,b)),'pairs':len(a)}
 g=p['graph']
 if not isinstance(g,dict) or len(g)>100 or any(not isinstance(v,list) or any(not isinstance(x,str) or x not in g for x in v) for v in g.values()):raise ValueError('Invalid graph')
 seen=set();active=set()
 def visit(k):
  if k in active:raise ValueError('Cycle detected')
  if k in seen:return
  active.add(k)
  for d in g[k]:visit(d)
  active.remove(k);seen.add(k)
 for k in g:visit(k)
 return {'acyclic':True,'nodes':len(g)}
