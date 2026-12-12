"""Build, validate, benchmark and generate the report. Run from the repository root."""
import argparse, csv, json, os, platform, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ.setdefault("OMPI_MCA_hwloc_base_binding_policy", "none")
os.environ.setdefault("OMP_DYNAMIC", "FALSE")
def cmd(args):return subprocess.check_output(args,text=True,stderr=subprocess.STDOUT)
def build():
    if sys.platform=='darwin':
        prefix=cmd(['brew','--prefix','libomp']).strip(); args=['clang','-O3','-std=c11','-Wall','-Wextra','-Xpreprocessor','-fopenmp','-I'+prefix+'/include','-L'+prefix+'/lib','-Wl,-rpath,'+prefix+'/lib','-lomp','-dynamiclib']
    else:args=['gcc','-O3','-std=c11','-Wall','-Wextra','-fopenmp','-fPIC','-shared']
    subprocess.run(args+['fuzz.c','-o','libfuzz.so'],check=True)
def execute(n,r,t,interval,seed):
    args=[sys.executable,'campaign.py','--inputs',str(n),'--threads',str(t),'--interval',str(interval),'--seed',str(seed)]
    if r>1:args=['mpiexec','-n',str(r)]+args+['--mpi']
    out=cmd(args);return json.loads(out.strip().splitlines()[-1])
def mode(r,t):return 'Sequential' if r*t==1 else 'OpenMP' if r==1 else 'MPI' if t==1 else 'Hybrid'
def main():
    p=argparse.ArgumentParser();p.add_argument('--local-only',action='store_true');p.add_argument('--repo-url',default='');p.add_argument('--output',default='results');p.add_argument('--quick',action='store_true');a=p.parse_args()
    if not a.local_only:
        if not shutil.which('mpiexec'):p.error('mpiexec missing; install MPI or use --local-only')
        from mpi4py import MPI
    build(); output=Path(a.output);output.mkdir(exist_ok=True,parents=True)
    log=[]
    def note(s):print(s,flush=True);log.append(s)
    note(cmd([sys.executable,'test_project.py']))
    cfg=json.loads(Path('config.json').read_text()); configurations=[(1,w) for w in cfg['workers']]
    if not a.local_only:configurations += [(w,1) for w in cfg['workers'] if w>1]+[tuple(x) for x in cfg['hybrid']]
    for r,t in configurations:
        first=execute(10003,r,t,137,42);second=execute(10003,r,t,137,42)
        fields=['inputs','coverage_mask','bug_mask','unique','duplicates','history']
        assert all(first[k]==second[k] for k in fields),(r,t)
        assert first['coverage']==40 and first['bugs']==4,(r,t,first)
        note(f'PASS: {mode(r,t)} {r}x{t}: exact input count, deterministic replay, all 40 coverage points and 4 seeded defects')
    sizes=cfg['sizes'] if not a.quick else [10000,50000,100000]; weak=cfg['weak_per_worker'] if not a.quick else 25000
    tasks=set()
    for r,t in configurations:
        for n in sizes+[weak*r*t]:tasks.add((n,r,t,cfg['default_interval']))
        for interval in cfg['intervals']:tasks.add((sizes[1],r,t,interval))
    rows=[]
    for n,r,t,interval in sorted(tasks):
        for seed in cfg['seeds']:
            row=execute(n,r,t,interval,seed)
            assert row['inputs']==n and row['unique']+row['duplicates']==n and 0<=row['coverage']<=40 and 0<=row['bugs']<=4
            row['mode']=mode(r,t);rows.append(row)
        note(f'Benchmark: {mode(r,t)} {r}x{t}, N={n}, interval={interval}: 3 trials complete')
    (output/'raw.json').write_text(json.dumps(rows,indent=2));keys=[k for k in rows[0] if k!='history']
    with (output/'raw.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys,extrasaction='ignore');w.writeheader();w.writerows(rows)
    machine=platform.processor() or platform.machine()
    if sys.platform=='darwin':machine=cmd(['sysctl','-n','machdep.cpu.brand_string']).strip()
    elif Path('/proc/cpuinfo').exists():machine=next((s.split(':',1)[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')),machine)
    quota=Path('/sys/fs/cgroup/cpu.max'); info=dict(platform=platform.platform(),cpu=machine,logical_cpus=os.cpu_count(),affinity=len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else os.cpu_count(),cpu_quota=quota.read_text().strip() if quota.exists() else 'not reported',python=platform.python_version(),compiler=cmd(['clang' if sys.platform=='darwin' else 'gcc','--version']).splitlines()[0],mpi=cmd(['mpiexec','--version']).splitlines()[0] if not a.local_only else 'not used',config=cfg,actual_sizes=sizes,weak_per_worker=weak,local_only=a.local_only,quick=a.quick)
    (output/'system.json').write_text(json.dumps(info,indent=2));(output/'validation.txt').write_text('\n'.join(log)+'\n')
    subprocess.run([sys.executable,'make_report.py','--output',str(output),'--repo-url',a.repo_url],check=True)
    archive=shutil.make_archive(str(ROOT/'HPC_Final_Results_For_Review'),'zip',root_dir=output)
    print(f'Results archive: {archive}')
if __name__=='__main__':main()
