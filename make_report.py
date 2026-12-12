"""Create a two-column report from measured campaign data, not hard-coded results."""
import argparse, json, statistics as st, math, html
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, FrameBreak, PageBreak, Paragraph, Spacer, Image, Table, TableStyle, KeepTogether
from xml.sax.saxutils import escape

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',default='results');p.add_argument('--repo-url',default='');p.add_argument('--screenshot',default='');a=p.parse_args();d=Path(a.output); rows=json.loads((d/'raw.json').read_text()); info=json.loads((d/'system.json').read_text()); cfg=info['config']; sizes=info['actual_sizes']; weak=info['weak_per_worker']; interval=cfg['default_interval']; largest=max(sizes); middle=sizes[1]; configs=sorted({(r['ranks'],r['threads']) for r in rows},key=lambda x:(x[0]!=1,x[1]!=1 and x[0]>1,x[0]*x[1],x))
    def label(c):
        r,t=c;return 'Seq.' if r*t==1 else f'OMP {t}' if r==1 else f'MPI {r}' if t==1 else f'Hybrid {r}x{t}'
    def sel(n,c,k=interval):return [r for r in rows if (r['inputs'],r['ranks'],r['threads'],r['interval'])==(n,*c,k)]
    def med(n,c,key='runtime',k=interval):return st.median(r[key] for r in sel(n,c,k))
    def speed(n,c):return med(n,(1,1))/med(n,c)
    best=max(configs,key=lambda c:speed(largest,c)); bestspeed=speed(largest,best); besttime=med(largest,best); base=med(largest,(1,1)); allcov=min(r['coverage'] for r in rows); allbugs=min(r['bugs'] for r in rows)
    plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':160})
    def plot(name,xlabel,ylabel,series,logx=False,logy=False):
        fig,ax=plt.subplots(figsize=(4.3,2.55))
        for name_,x,y in series:ax.plot(x,y,marker='o',markersize=3,label=name_)
        ax.set(xlabel=xlabel,ylabel=ylabel);ax.grid(alpha=.23)
        if logx:ax.set_xscale('log')
        if logy:ax.set_yscale('log')
        if len(series)>1:ax.legend(fontsize=7,loc='best',ncol=2 if len(series)>4 else 1)
        fig.tight_layout(); path=d/(name+'.png');fig.savefig(path,bbox_inches='tight');plt.close(fig);return path
    runtime=plot('runtime','Total inputs','Median runtime (s)',[(label(c),sizes,[med(n,c) for n in sizes]) for c in configs],True,True)
    scaling=plot('strong_scaling','Total inputs','Speedup vs sequential',[(label(c),sizes,[speed(n,c) for n in sizes]) for c in configs],True)
    intervals=cfg['intervals']; synchronization=plot('sync','Inputs per worker per round','Synchronization (% of time)',[(label(c),intervals,[100*med(middle,c,'sync',k)/med(middle,c,'runtime',k) for k in intervals]) for c in configs],True)
    dup=plot('duplicates','Inputs per worker per round','Duplicate inputs (%)',[(label(c),intervals,[100*med(middle,c,'duplicates',k)/middle for k in intervals]) for c in configs],True)
    series=[]
    for c in configs:
        h=sel(middle,c,min(intervals))[0]['history'];h=[r for r in h if r[0]<=min(20000,middle)];series.append((label(c),[0]+[r[0] for r in h],[0]+[r[1] for r in h]))
    coverage=plot('coverage','Executed inputs','Coverage points (of 40)',series,False)
    W,H=letter; left=43; gutter=16; cw=(W-2*left-gutter)/2
    body=ParagraphStyle('body',fontName='Times-Roman',fontSize=10.2,leading=12.3,alignment=TA_JUSTIFY,spaceAfter=7)
    heading=ParagraphStyle('heading',parent=body,fontName='Times-Bold',fontSize=12,leading=14,spaceBefore=5,spaceAfter=8,keepWithNext=True)
    sub=ParagraphStyle('sub',parent=body,fontName='Times-Bold',fontSize=10.4,leading=12,spaceBefore=4,spaceAfter=4,keepWithNext=True)
    cap=ParagraphStyle('cap',parent=body,fontName='Times-Italic',fontSize=9,leading=10.5,alignment=TA_CENTER,spaceAfter=8)
    small=ParagraphStyle('small',parent=body,fontSize=9,leading=11,spaceAfter=5)
    abstract=ParagraphStyle('abstract',parent=body,fontName='Times-Bold',fontSize=9.7,leading=11.7,spaceAfter=12)
    doc=BaseDocTemplate(str(d/'Final_Report.pdf'),pagesize=letter,title='Parallel Fuzzing-Oriented Program Input Generation',author='Angel L Ramos Rodríguez')
    def frames(top):return [Frame(left+i*(cw+gutter),43,cw,H-top-43,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0,id=str(i)) for i in range(2)]
    def page(canvas,doc):
        canvas.setFont('Times-Roman',9);canvas.drawCentredString(W/2,25,str(doc.page))
        if doc.page==6 and a.screenshot and Path(a.screenshot).exists():
            from PIL import Image as PI
            with PI.open(a.screenshot) as im: iw,ih=im.size
            dw=min(W-2*left, 170*iw/ih); dh=dw*ih/iw
            canvas.drawImage(a.screenshot,(W-dw)/2,55,width=dw,height=dh,mask='auto')
            canvas.setFont('Times-Italic',9);canvas.drawCentredString(W/2,43,'Figure 6: Terminal output showing validation and benchmark completion (excerpt).')
        if doc.page==1:
            canvas.setFont('Times-Bold',17);canvas.drawCentredString(W/2,H-52,'Parallel Fuzzing-Oriented Program Input Generation')
            canvas.setFont('Times-Roman',11);canvas.drawCentredString(W/2,H-80,'Angel L Ramos Rodríguez');canvas.drawCentredString(W/2,H-94,'Computer Science and Engineering Department');canvas.drawCentredString(W/2,H-108,'University of Puerto Rico');canvas.drawCentredString(W/2,H-122,'Mayagüez, Puerto Rico')
            if a.repo_url:
                label_text='GitHub repository: '
                canvas.setFont('Times-Bold',11)
                label_width=canvas.stringWidth(label_text,'Times-Bold',11)
                url_width=canvas.stringWidth(a.repo_url,'Times-Roman',11)
                x=(W-label_width-url_width)/2; y=H-143
                canvas.drawString(x,y,label_text)
                canvas.setFont('Times-Roman',11); canvas.setFillColor(colors.HexColor('#24466a'))
                canvas.drawString(x+label_width,y,a.repo_url)
                canvas.setStrokeColor(colors.HexColor('#24466a')); canvas.setLineWidth(.5)
                canvas.line(x+label_width,y-1.5,x+label_width+url_width,y-1.5)
                canvas.linkURL(a.repo_url,(x+label_width,y-3,x+label_width+url_width,y+11),relative=0,thickness=0)
                canvas.setFillColor(colors.black)
    doc.addPageTemplates([PageTemplate(id='first',frames=frames(165 if a.repo_url else 150),onPage=page,autoNextPageTemplate='other'),PageTemplate(id='other',frames=frames(43),onPage=page)])
    story=[]
    def P(s,style=body):story.append(Paragraph(s,style))
    def h(s):P(s,heading)
    def sh(s):P(s,sub)
    def col():story.append(FrameBreak())
    def pg():story.append(PageBreak())
    def fig(path,caption):
        from PIL import Image as PI
        with PI.open(path) as im:w,h_=im.size
        width=cw; height=width*h_/w
        if height>185:width*=185/height;height=185
        story.append(KeepTogether([Image(str(path),width=width,height=height),Paragraph(caption,cap)]))
    def table(data, widths, title):
        P(title,cap); t=Table(data,colWidths=widths,repeatRows=1); t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,0),'Times-Bold'),('FONTNAME',(0,1),(-1,-1),'Times-Roman'),('FONTSIZE',(0,0),(-1,-1),8.3),('LEADING',(0,0),(-1,-1),10),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8e8e8')),('LINEBELOW',(0,0),(-1,0),.55,colors.black),('LINEBELOW',(0,-1),(-1,-1),.55,colors.black),('ALIGN',(1,0),(-1,-1),'RIGHT'),('LEFTPADDING',(0,0),(-1,-1),3),('RIGHTPADDING',(0,0),(-1,-1),3),('TOPPADDING',(0,0),(-1,-1),2.5),('BOTTOMPADDING',(0,0),(-1,-1),2.5)]));story.append(t);story.append(Spacer(1,9))
    scope='sequential and shared-memory' if info['local_only'] else 'sequential, shared-memory, distributed and hybrid'
    bestname={'Seq.':'the sequential implementation'}.get(label(best),('the fastest parallel configuration'))
    P(f'Abstract: This project implements a coverage-guided mutation fuzzer for a synthetic pricing program with four intentional logic defects. The same target and mutation engine are used to compare {scope} execution. Experiments vary the input count, worker count and frequency of coverage sharing. At {largest:,} inputs, {bestname} completed the workload in {besttime:.3f} seconds compared with {base:.3f} seconds for sequential execution, corresponding to a speedup of {bestspeed:.2f}. Every measured campaign reached {"all" if allcov==40 else "at least"} {allcov} coverage points and found {"all" if allbugs==4 else "at least"} {allbugs} seeded defects. The study also examines duplicate inputs, synchronization cost and scaling. Results characterize the trade-off between parallel throughput and coordination on a controlled workload.',abstract)
    h('1. INTRODUCTION')
    P('Software testing attempts to expose incorrect behavior before a program is deployed. Conventional test cases are useful for known requirements, but manually specifying every combination of inputs becomes difficult as the input space grows. Fuzzing automates this exploration by repeatedly generating or modifying test inputs and executing a target. It can reveal unexpected behavior that is not covered by a small collection of hand-written tests.')
    P('The cost of executing a single test may be small, yet the accumulated cost of hundreds of thousands or millions of executions is substantial. Parallel computing offers an opportunity to divide these executions across available processing resources. However, the work is not entirely independent: a coverage-guided fuzzer uses information from previous executions to decide which inputs to retain and mutate. If workers never communicate, they may repeatedly explore similar behavior. If they communicate too often, coordination can reduce the performance advantage.')
    col();sh('Background and research question')
    P('Coverage-guided greybox fuzzing uses lightweight feedback from executions to select interesting inputs. When a generated input exposes previously unseen behavior, it is added to a collection of seeds. Later tests can mutate that seed to explore related behavior. Böhme et al. [1] discuss the relationship between seed selection, repeated exploration and coverage in greybox fuzzing. This project uses a simplified version of this idea rather than implementing a full production fuzzer.')
    P('The research question is whether distributing input generation and execution across multiple workers can increase throughput while preserving the ability to explore the target and detect its known defects. The frequency at which workers exchange coverage and representative inputs is a controllable experimental variable. More frequent exchanges may reduce redundant exploration, although they also require additional synchronization.')
    sh('Scope and contributions')
    P('The target is a synthetic basket-pricing function with a small, finite input space. It performs deterministic arithmetic on a basket of 64 items. Four pricing errors are intentionally inserted so that detection quality can be measured against known outcomes. This choice avoids external systems, private datasets and uncontrolled targets.')
    P('The contributions are a common native mutation engine, a sequential reference campaign, a shared-memory implementation using OpenMP, a distributed implementation using the Message Passing Interface through Python, and a hybrid implementation that combines the two. The study defines comparable experiments for strong and weak scaling, evaluates duplicate inputs exactly and records the growth of instrumented coverage.')
    P('The goal is not to claim that a toy program represents all real-world fuzzing workloads. Instead, the controlled environment makes the effect of parallel execution and synchronization observable while keeping the implementation reproducible and the results verifiable.')
    pg();h('2. METHODS');sh('2.1 Target program and data')
    P('Each generated input is an unsigned 20-bit integer. Four five-bit fields encode a product group, quantity pattern, discount percentage and shipping zone. Each field ranges from 0 to 31. The input domain therefore contains 1,048,576 distinct values. No dataset needs to be downloaded: the initial seed, random generator seeds and all experimental settings are provided in the source repository.')
    P('For a basket item at index i from 0 to 63, the unit price is 10 + ((17i + 13a + 7d) mod 101), and the quantity is 1 + ((3i + b) mod 9), where a, b, c and d represent the four fields. The correct subtotal is the sum of price multiplied by quantity over all items. The expected total subtracts the integer discount (subtotal multiplied by c divided by 100) and adds shipping of 25 + 3d. All amounts are represented as integers so that comparisons are exact.')
    table([['Defect','Activation condition','Error'],['D1','a = 31, b >= 24','+7'],['D2','c = 0, d = 31','-11'],['D3','b = 0, c >= 28','+13'],['D4','a = 0, d = 0','-17']],[46,cw-89,43],'Table 1: Intentionally seeded pricing errors.')
    P('The target computes the basket total and applies any active defect. A separate reference function implements the correct pricing specification without the defect conditions. The fuzzer compares the actual total with the reference result. The four defect identifiers are recorded when a mismatch occurs. Multiple errors can be active for the same input, and the specified error amounts do not cancel one another.')
    sh('2.2 Coverage instrumentation')
    P('Each field is divided into eight bins, providing 32 coverage points. The true and false outcomes of the four defect predicates supply another eight points. These 40 points are stored in a 64-bit mask. An input activates one bin per field and one outcome per predicate. Coverage is the number of distinct bits observed divided by 40; it is a deliberately defined behavioral metric, not source-line coverage.')
    col();sh('2.3 Mutation and feedback')
    P('Each worker has a private random generator, seed corpus, coverage mask, representative inputs, defect mask and bitmap of tested inputs. The initial corpus contains the same valid seed. The random generator is initialized from the trial seed and a unique worker index. A test begins by selecting a random corpus entry. One of four equally likely mutation strategies is applied: flip a single bit, replace a five-bit field, change the lower ten bits using a random mask, or generate a fresh 20-bit value. The result always belongs to the defined input domain.')
    P('The worker executes the target and reference, records any mismatch, updates the input bitmap and merges the coverage mask. If the test exposes one or more previously unseen coverage points, its input is retained in the corpus and becomes the representative for those points. At most 40 new coverage-bearing entries can be added, in addition to the initial seed; the allocated corpus has 64 entries. This bound avoids unbounded memory growth.')
    P('The random generator and corpus are private to a worker. Consequently the local loop does not acquire locks to update coverage or to generate inputs. The only shared decision is made at the end of a round, when the accumulated masks and their representative inputs are combined.')
    sh('2.4 Campaign algorithm')
    for s in ['1. Initialize workers, random seeds and private state.','2. Divide the remaining execution budget into a round of at most K inputs per worker.','3. Each worker mutates seeds and executes its assigned inputs.','4. Merge coverage and defect masks; distribute representatives for newly observed points.','5. Record cumulative coverage and repeat until the budget is exhausted.','6. Union the input bitmaps and compute the number of unique and duplicate inputs.']:P(s,small)
    P('A round is limited by the remaining global input budget, and integer division with remainder distributes partial rounds. The final execution count must equal the requested total even if it is not divisible by the worker count. No test is removed from the execution budget simply because its input was encountered earlier.')
    pg();sh('2.5 Sequential and parallel architectures')
    P('The sequential baseline runs one native worker directly without an OpenMP parallel region or MPI communication. It uses the same target, random mutations, reference and instrumentation as all parallel configurations. This avoids comparing optimized native code against a slower interpreted implementation.')
    P('In the shared-memory implementation, OpenMP creates a team of workers with static assignment of worker states [2]. Each thread writes only to its assigned private state. At the end of each round, the calling process merges the masks and propagates representative inputs. The number of threads returned by the native routine is checked against the requested team size.')
    P('The distributed architecture uses MPI4Py [3] for communication between independent processes launched by the MPI runtime, each with a private worker. A Python allgather exchanges coverage masks, defect masks and representatives among ranks. Every rank combines them in the same rank order. The hybrid configuration executes the same communication step but uses an OpenMP team within each rank. The number of workers is the product of ranks and threads per rank.')
    P('All architectures use an exact bitmap for the 20-bit input domain. Each worker allocates 128 KiB. Local bitmaps are combined at campaign termination; the MPI driver gathers rank-level bitmaps and performs the final union at rank zero. This makes the duplicate count exact rather than an estimate based on hash collisions or a random sample.')
    sh('2.6 Experimental design')
    P(f'The measured total input counts are {", ".join(f"{n:,}" for n in sizes)}. Strong scaling keeps the input count fixed while changing the number of workers. Weak scaling assigns {weak:,} inputs per worker. The synchronization study uses {middle:,} total inputs and intervals of {", ".join(f"{k:,}" for k in intervals)} inputs per worker per round. The default interval is {interval:,}. Each configuration is repeated with trial seeds {", ".join(map(str,cfg["seeds"]))}.')
    P('The median of the three measurements is used to summarize timing. Different worker counts can produce different input sequences, because each worker has its own random stream and receives feedback at different points. Therefore comparisons hold the execution budget constant rather than assuming identical candidate sequences.')
    col();sh('2.7 Performance and quality metrics')
    P('Runtime T is the elapsed wall-clock time from the start of the campaign to its final coverage synchronization. Initialization, process launch, final bitmap aggregation and report generation are excluded. For distributed runs, the maximum elapsed duration over the ranks is used. Timing includes mutation, target and reference execution, coverage recording and periodic synchronization.')
    P('Throughput is N/T, where N is the number of executed inputs. Strong-scaling speedup is S = T(1)/T(p), and efficiency is E = S/p, where p is the total number of workers. Weak-scaling efficiency is T(1,N0)/T(p,pN0), where N0 is the fixed input count per worker. Each comparison uses the matching default interval and median runtime.')
    P('The synchronization timer measures coverage export, exchange, merge and import. The MPI communication timer measures the allgather portion, including time spent waiting for other ranks. Both exclude the final bitmap collection. For MPI, maximum accumulated rank times are reported; these maxima need not come from the same rank. The synchronization share is computed from the median times.')
    P('Quality metrics are the number of coverage points found, the number of distinct seeded defects discovered, and the duplicate fraction (N minus unique inputs, divided by N). The coverage trace records cumulative observations at synchronization boundaries. Coarse synchronization intervals therefore reduce the resolution of the trace; early coverage comparisons use the smallest interval.')
    sh('2.8 Reproducibility and validation')
    P('The implementation uses C for the target and worker loop, Python for orchestration and reporting, OpenMP for threads, and MPI4Py for rank communication. The code includes a configuration file, dependency list, build instructions, automated validation, raw data and plotting scripts. The target and inputs are generated entirely by the included code. The original trial records, coverage traces, system information and validation log are archived in the measurements directory.')
    if a.repo_url:P('<b>GitHub repository:</b><br/><link href="'+escape(a.repo_url)+'" color="#24466a">'+escape(a.repo_url)+'</link>',small)
    else:P('Source code is included in the accompanying project archive. A public repository link has not been established.')
    P('Validation checks all four individual seeded defects, a defect-free example, and 10,000 deterministic random inputs against the reference. A separate test checks mask and representative merging. Each measured architecture also runs a 10,003-input campaign twice and checks identical coverage, defect masks, input counts, duplicate counts and traces across replays.')
    pg();h('3. RESULTS');sh('3.1 Experimental environment')
    P(f'The measurements were collected on {escape(info["cpu"])} ({escape(info["platform"])}). Python {escape(info["python"])} and {escape(info["compiler"])} were used. The system reported {info["logical_cpus"]} logical CPUs. The experiments used at most four workers on a single machine. The MPI runtime was {escape(info["mpi"])}.')
    if info['local_only']:P('This measurement environment did not provide an MPI runtime. The results in this version therefore cover the sequential and shared-memory implementations only. Distributed and hybrid configurations are implemented but are not represented as measured results. A full run is needed to evaluate those architectures.')
    P(f'All tested configurations completed the deterministic replay validation. In the benchmark dataset there are {len(rows)} individual trials. Across those trials, the minimum measured coverage is {allcov}/40 and the minimum distinct defect count is {allbugs}/4. The input count and duplicate accounting are checked by the runner.')
    sh('3.2 Strong scaling')
    data=[['Mode','Time (s)','Speedup','Eff. %']]
    for c in configs:data.append([label(c),f'{med(largest,c):.4f}',f'{speed(largest,c):.2f}',f'{100*speed(largest,c)/(c[0]*c[1]):.1f}'])
    table(data,[cw-141,54,45,42],f'Table 2: Median performance for {largest:,} inputs.')
    P(f'The sequential median at the largest input count is {base:.4f} s, compared with {besttime:.4f} s for {escape(label(best))}. The best observed speedup at this size is {bestspeed:.2f}, a runtime reduction of {100*(1-besttime/base):.1f}%. Its corresponding worker efficiency is {100*bestspeed/(best[0]*best[1]):.1f}%. These results include periodic synchronization but exclude the cost of launching a new process.')
    if (1,4) in configs and (4,1) in configs and (2,2) in configs:P(f'At {largest:,} inputs, the four-thread OpenMP run took {med(largest,(1,4)):.4f} s, four MPI ranks took {med(largest,(4,1)):.4f} s, and the hybrid took {med(largest,(2,2)):.4f} s. The differences are consistent with the additional interprocess exchange cost, but the experiment does not isolate all causes of that difference.')
    col();fig(runtime,'Figure 1: Runtime across input counts (median of three trials).');fig(scaling,'Figure 2: Strong-scaling speedup relative to matching sequential runs.')
    P('Figures 1 and 2 show how the timing relationship changes with problem size. Larger workloads provide more opportunity to amortize the cost of entering a parallel region and exchanging coverage. The measured speedup may differ from ideal linear scaling because synchronization, thread scheduling, memory traffic and processor availability contribute to the runtime. The results do not assume that adding workers always improves performance.')
    pg();sh('3.3 Weak scaling and throughput')
    data=[['Mode','Inputs','Time (s)','Weak eff.']]
    for c in configs:
        n=weak*c[0]*c[1];data.append([label(c),f'{n:,}',f'{med(n,c):.4f}',f'{100*med(weak,(1,1))/med(n,c):.1f}%'])
    table(data,[cw-148,62,45,41],'Table 3: Weak scaling with fixed inputs per worker.')
    data=[['Mode','Inputs/s','Unique %','Defects']]
    for c in configs:data.append([label(c),f'{largest/med(largest,c):,.0f}',f'{100*med(largest,c,"unique")/largest:.1f}',f'{med(largest,c,"bugs"):.0f}/4'])
    table(data,[cw-151,66,44,41],f'Table 4: Throughput and quality at {largest:,} inputs.')
    P(f'At {weak:,} inputs per worker, {escape(label(best))} achieved a weak-scaling efficiency of {100*med(weak,(1,1))/med(weak*best[0]*best[1],best):.1f}%. Weak scaling increases total work with the number of workers; ideal weak scaling keeps runtime constant. Table 3 reports the measured deviation from that ideal. Throughput in Table 4 expresses the amount of completed work per second. The exact distinct-input percentage can decline as the budget increases, because the finite input domain necessarily produces repeated candidates. A duplicate is not automatically a failure: revisiting seeds is part of the mutation strategy.')
    sh('3.4 Synchronization overhead')
    fig(synchronization,'Figure 3: Synchronization share versus exchange interval.')
    P(f'For {escape(label(best))}, synchronization accounted for {100*med(middle,best,"sync",min(intervals))/med(middle,best,"runtime",min(intervals)):.1f}% of campaign time at the smallest interval and {100*med(middle,best,"sync",max(intervals))/med(middle,best,"runtime",max(intervals)):.1f}% at the largest. A smaller interval results in more exchange rounds for a fixed budget. The measured coordination time includes local state processing and, where applicable, rank communication. Table 5 separates the communication portion for distributed configurations.')
    col();fig(dup,'Figure 4: Duplicate fraction versus synchronization interval.');fig(coverage,'Figure 5: Coverage growth, first trial, smallest interval.')
    P('The coverage curves describe progress at observed round boundaries, not the exact execution at which an individual point was first discovered. The curves use the same initial trial seed and interval, but independent worker streams. Final coverage is a coarse metric for this small target; saturation does not establish that every input or execution path has been tested.')
    P(f'For {escape(label(best))}, the duplicate fraction was {100*med(middle,best,"duplicates",min(intervals))/middle:.1f}% at the smallest interval and {100*med(middle,best,"duplicates",max(intervals))/middle:.1f}% at the largest. Duplicate fractions show the interaction between input reuse, the finite domain and coordination. The synchronization interval changes the timing at which useful representatives become available to other workers, but it does not guarantee a reduction in duplicates. The plot reports the actual observed relationship rather than assuming that more frequent sharing is always beneficial.')
    pg();sh('3.5 Synchronization and correctness evidence')
    data=[['Mode','Sync ms','MPI ms','Time ms']]
    for c in configs:data.append([label(c),f'{1000*med(middle,c,"sync",min(intervals)):.2f}',f'{1000*med(middle,c,"communication",min(intervals)):.2f}',f'{1000*med(middle,c,"runtime",min(intervals)):.2f}'])
    table(data,[cw-145,49,46,50],f'Table 5: Median times at interval {min(intervals):,}.')
    P('The communication column is zero for non-MPI configurations. The timing excludes final distinct-input aggregation, which is performed once after each campaign. This distinction is important when interpreting the figures as campaign throughput rather than complete application latency.')
    if a.screenshot and Path(a.screenshot).exists():P('Figure 6 shows the actual terminal output from the benchmark run, including successful parallel validation and completion of the largest workload. The middle portion of the terminal output is omitted for readability; the complete validation log is archived with the measurements.')
    else:
        log=(d/'validation.txt').read_text().splitlines(); sample=[x for x in log if x.startswith('PASS:')]
        P('Validation output (execution log excerpt):',small)
        for x in sample:P(escape(x),small)
    P('The validation procedure provides evidence that the arithmetic oracle agrees with the target on defect-free cases and detects each intentionally seeded pricing fault. The replay checks demonstrate reproducibility for each measured configuration; they do not require different worker counts to execute identical random sequences.')
    col();h('4. CONCLUSIONS')
    P(f'This project implements a coverage-guided mutation fuzzer and a common workload for comparing parallel architectures. At {largest:,} inputs, the best measured configuration is {escape(label(best))}, with a median speedup of {bestspeed:.2f} relative to sequential execution. Across the measured experiments, the minimum coverage was {allcov} of 40 points and the minimum number of distinct defects found was {allbugs} of four.')
    P('The experiments highlight the importance of coordination frequency and workload size. Independent workers reduce contention in the mutation loop, but periodic synchronization introduces a measurable cost. The exact duplicate count gives an additional view of exploration quality beyond throughput alone. A limitation is that the synthetic target has a small finite input domain and coverage saturates quickly. Results from one computer cannot be generalized to a distributed cluster or a larger production fuzzer. Three trials per configuration provide a limited view of timing variability.')
    if info['local_only']:P('The distributed and hybrid measurements remain necessary to complete the architecture comparison. No speedup or communication result is claimed for an untested implementation.')
    P('Future work could use more complex synthetic targets with additional coverage points, compare alternative corpus-sharing policies and include end-to-end process startup and final aggregation in a separate latency study. Multi-node execution would allow the impact of network communication to be distinguished from local process coordination.')
    h('REFERENCES')
    for x in ['[1] M. Böhme, V.-T. Pham, and A. Roychoudhury. Coverage-based greybox fuzzing as Markov chain. ACM CCS, pages 1032–1043, 2016. doi:10.1145/2976749.2978428.','[2] OpenMP Architecture Review Board. OpenMP Application Programming Interface, Version 5.2, 2021. https://www.openmp.org/specifications/.','[3] L. Dalcin et al. MPI for Python documentation. https://mpi4py.readthedocs.io/.']:P(x,small)
    doc.build(story);print(f'Report generated: {d/"Final_Report.pdf"}')
if __name__=='__main__':main()
