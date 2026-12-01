import awakening as a
assert len(a.registry()['agents'])==67
assert len({x['instructions'] for x in a.registry()['agents']})==67
assert a.execute('B06-A02','cash_flow',{'inflows':['0.1','0.2'],'outflows':['0.1']})['net']=='0.2'
assert a.execute('B10-A09','paired_benchmark',{'baseline':[50,80],'candidate':[60,70]})['regressions']==1
assert a.execute('B02-A02','text_metrics',{'text':'one two'})['words']==2
assert a.execute('B01-A03','dependency_check',{'graph':{'a':[],'b':['a']}})['acyclic']
for agent,skill,payload in [('B02-A01','cash_flow',{}),('B01-A03','dependency_check',{'graph':{'a':['a']}})]:
 try:a.execute(agent,skill,payload);raise AssertionError('accepted invalid request')
 except ValueError:pass
try:a.validate_output('{}');raise AssertionError('accepted invalid output')
except ValueError:pass
print('PASS: 67 distinct contracts, four skills, authorization, cycle and schema rejection')
