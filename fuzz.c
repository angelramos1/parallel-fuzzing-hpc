#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <omp.h>
#define DOMAIN (1u<<20)
#define BYTES (DOMAIN/8)
#define COVERAGE_BITS 40
#define MAX_CORPUS 64

typedef struct { uint64_t coverage; uint32_t bugs; int expected, actual; } Result;
/* Synthetic shopping basket: 64 deterministic items; four independent pricing defects. */
Result evaluate(uint32_t x) {
    unsigned a=x&31,b=(x>>5)&31,c=(x>>10)&31,d=(x>>15)&31;
    unsigned v[4]={a,b,c,d}; uint64_t cov=0; int subtotal=0;
    for (int j=0;j<4;j++) { cov |= 1ULL<<(j*8+v[j]/4); }
    for (unsigned i=0;i<64;i++) {
        unsigned price=10+((i*17+a*13+d*7)%101);
        unsigned quantity=1+((i*3+b)%9);
        subtotal += (int)(price*quantity);
    }
    int discount=(subtotal*(int)c)/100, shipping=25+(int)d*3;
    int expected=subtotal-discount+shipping, actual=expected;
    unsigned bugs=0;
    if (a==31 && b>=24) {actual+=7; bugs|=1;}
    if (c==0 && d==31) {actual-=11; bugs|=2;}
    if (b==0 && c>=28) {actual+=13; bugs|=4;}
    if (a==0 && d==0) {actual-=17; bugs|=8;}
    for (int j=0;j<4;j++) cov |= 1ULL<<(32+2*j+((bugs>>j)&1));
    return (Result){cov,bugs,expected,actual};
}
/* Independent reference uses the specified pricing rule, not the seeded faults. */
int reference(uint32_t x) {
    int a=x%32,b=(x/32)%32,c=(x/1024)%32,d=x/32768;
    int total=0;
    for(int i=0;i<64;i++) total+=(10+(i*17+a*13+d*7)%101)*(1+(i*3+b)%9);
    return total-(total*c)/100+25+3*d;
}
typedef struct { uint64_t rng,cov,count; uint32_t bugs, corpus[MAX_CORPUS], reps[COVERAGE_BITS]; int size; unsigned char seen[BYTES]; } Worker;
static uint64_t next(Worker *w) {uint64_t x=w->rng; x^=x>>12; x^=x<<25; x^=x>>27; w->rng=x; return x*2685821657736338717ULL;}
static void add(Worker *w,uint32_t x,uint64_t mask) {
    uint64_t fresh=mask&~w->cov;
    if(fresh && w->size<MAX_CORPUS) w->corpus[w->size++]=x;
    for(int j=0;j<COVERAGE_BITS;j++) if(fresh&(1ULL<<j)) w->reps[j]=x;
    w->cov|=mask;
}
void *create_workers(int n,uint64_t seed,int rank) {
    Worker *w=calloc((size_t)n,sizeof(Worker)); if(!w)return NULL;
    for(int i=0;i<n;i++) {w[i].rng=seed+0x9e3779b97f4a7c15ULL*((uint64_t)rank*n+i+1); if(!w[i].rng)w[i].rng=1; w[i].corpus[w[i].size++]=0x84210; }
    return w;
}
static void run_worker(Worker *w,uint64_t n) {
    for(uint64_t i=0;i<n;i++) {
        uint32_t x=w->corpus[next(w)%w->size];
        unsigned field=next(w)%4;
        switch(next(w)%4) {
            case 0:x^=1u<<(next(w)%20);break;
            case 1:x=(x&~(31u<<(5*field)))|((uint32_t)(next(w)%32)<<(5*field));break;
            case 2:x^=(uint32_t)(next(w)&1023);break;
            default:x=(uint32_t)(next(w)&(DOMAIN-1));break;
        }
        Result r=evaluate(x); int oracle=reference(x);
        if(r.actual!=oracle) w->bugs|=r.bugs;
        add(w,x,r.coverage); w->seen[x>>3]|=(unsigned char)(1u<<(x&7)); w->count++;
    }
}
int run_round(void *ptr,int n,uint64_t total) {
    Worker *w=ptr; int actual=1;
    if(n==1) {run_worker(w,total);return 1;}
    #pragma omp parallel num_threads(n)
    {
        #pragma omp single
        actual=omp_get_num_threads();
        #pragma omp for schedule(static)
        for(int i=0;i<n;i++) run_worker(w+i,total/n+((uint64_t)i<total%n));
    }
    return actual;
}
void export_state(void *ptr,int n,uint64_t *cov,uint32_t *bugs,uint32_t *reps) {
    Worker *w=ptr; *cov=0; *bugs=0;
    for(int i=0;i<n;i++) {for(int j=0;j<COVERAGE_BITS;j++) if((w[i].cov&~*cov)&(1ULL<<j))reps[j]=w[i].reps[j]; *cov|=w[i].cov; *bugs|=w[i].bugs;}
}
void import_state(void *ptr,int n,uint64_t cov,const uint32_t *reps) {
    Worker *w=ptr;
    for(int i=0;i<n;i++) for(int j=0;j<COVERAGE_BITS;j++) if((cov&~w[i].cov)&(1ULL<<j)) {uint32_t x=reps[j];add(w+i,x,evaluate(x).coverage);}
}
uint64_t export_seen(void *ptr,int n,unsigned char *seen) {
    Worker *w=ptr; uint64_t count=0; memset(seen,0,BYTES);
    for(int i=0;i<n;i++){count+=w[i].count;for(unsigned j=0;j<BYTES;j++)seen[j]|=w[i].seen[j];}return count;
}
void destroy_workers(void *p){free(p);}
