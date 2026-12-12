"""Execute one deterministic fuzzing campaign using the native worker engine."""
import argparse, ctypes as C, json, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BITS=40; BYTES=1<<17
class Result(C.Structure):
    _fields_=[('coverage',C.c_uint64),('bugs',C.c_uint32),('expected',C.c_int),('actual',C.c_int)]
def library():
    l=C.CDLL(str(ROOT/'libfuzz.so'))
    u64=C.c_uint64; u32=C.c_uint32; ptr=C.c_void_p; i=C.c_int
    signatures={'evaluate':([u32],Result),'reference':([u32],i),'create_workers':([i,u64,i],ptr),'run_round':([ptr,i,u64],i),'export_state':([ptr,i,C.POINTER(u64),C.POINTER(u32),C.POINTER(u32)],None),'import_state':([ptr,i,u64,C.POINTER(u32)],None),'export_seen':([ptr,i,C.POINTER(C.c_ubyte)],u64),'destroy_workers':([ptr],None)}
    for name,(args,res) in signatures.items():
        f=getattr(l,name);f.argtypes=args;f.restype=res
    return l
def merge(states):
    mask=bugs=0; reps=[0]*BITS
    for m,b,r in states:
        for j in range(BITS):
            if (m&~mask)>>j&1: reps[j]=r[j]
        mask|=m;bugs|=b
    return mask,bugs,reps
def run(a):
    comm=None
    if a.mpi:
        from mpi4py import MPI
        comm=MPI.COMM_WORLD
    rank=comm.rank if comm else 0; ranks=comm.size if comm else 1
    l=library(); p=l.create_workers(a.threads,a.seed,rank)
    if not p:raise MemoryError('worker allocation failed')
    workers=ranks*a.threads; done=0; sync=0; communication=0; history=[]; mask=bugs=0; reps=[0]*BITS
    if comm:comm.Barrier()
    start=time.perf_counter()
    try:
        while done<a.inputs:
            batch=min(a.inputs-done,a.interval*workers)
            local=batch//ranks+(rank<batch%ranks)
            if l.run_round(p,a.threads,local)!=a.threads:raise RuntimeError('OpenMP team size mismatch')
            m=C.c_uint64();b=C.c_uint32();r=(C.c_uint32*BITS)()
            t=time.perf_counter();l.export_state(p,a.threads,C.byref(m),C.byref(b),r)
            state=(m.value,b.value,list(r))
            if comm:
                tc=time.perf_counter();states=comm.allgather(state);communication+=time.perf_counter()-tc
            else:states=[state]
            mask,bugs,reps=merge(states);l.import_state(p,a.threads,mask,(C.c_uint32*BITS)(*reps))
            sync+=time.perf_counter()-t;done+=batch
            if rank==0:history.append([done,mask.bit_count(),bugs.bit_count()])
        elapsed=time.perf_counter()-start
        seen=(C.c_ubyte*BYTES)();count=l.export_seen(p,a.threads,seen);bitmap=int.from_bytes(bytes(seen),'little')
        if comm:
            elapsed=comm.reduce(elapsed,op=MPI.MAX,root=0);sync=comm.reduce(sync,op=MPI.MAX,root=0);communication=comm.reduce(communication,op=MPI.MAX,root=0)
            maps=comm.gather(bitmap,root=0);count=comm.reduce(count,op=MPI.SUM,root=0)
            if rank==0:
                bitmap=0
                for x in maps:bitmap|=x
        if rank==0:
            assert count==a.inputs and mask.bit_count()<=BITS
            unique=bitmap.bit_count()
            return dict(inputs=count,ranks=ranks,threads=a.threads,seed=a.seed,interval=a.interval,runtime=elapsed,sync=sync,communication=communication,coverage=mask.bit_count(),bugs=bugs.bit_count(),unique=unique,duplicates=count-unique,history=history,coverage_mask=mask,bug_mask=bugs)
    finally:l.destroy_workers(p)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=int,required=True);p.add_argument('--threads',type=int,default=1);p.add_argument('--seed',type=int,default=42);p.add_argument('--interval',type=int,default=10000);p.add_argument('--mpi',action='store_true');a=p.parse_args()
    if min(a.inputs,a.threads,a.interval)<1 or not 0<=a.seed<2**64:p.error('positive inputs, threads, interval and unsigned seed required')
    result=run(a)
    if result is not None:print(json.dumps(result))
