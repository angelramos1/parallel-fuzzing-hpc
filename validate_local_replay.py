import run_project as r
for t in (1,2,4):
    a=r.execute(10003,1,t,137,42); b=r.execute(10003,1,t,137,42)
    assert all(a[k]==b[k] for k in ['inputs','coverage_mask','bug_mask','unique','duplicates','history'])
    assert a['inputs']==10003 and a['coverage']==40 and a['bugs']==4
    print(f'PASS {t} worker(s): 10,003 inputs, replay identical')
    print(f'  Coverage: {a["coverage"]}/40; defects: {a["bugs"]}/4')
