"""Plan repeat visits using only text inputs to stock HAKATON. Python 3.10+."""
import csv, math, shutil, subprocess, json, hashlib
from pathlib import Path
from itertools import combinations
from functools import lru_cache

here=Path(__file__).resolve().parent
core=here.parent/'42core'
team=here/'Team'
end=46800
coords=[tuple(map(float,l.split()[2:4])) for l in (team/'Inp_Sim.txt').read_text().split('! Number of Ground Stations')[1].splitlines()[1:41]]
groups=[[] for _ in range(4)]
for row in csv.DictReader((team/'plan.csv').open()):
    groups[int(row['sc'])].append(int(row['goal']))


def direction(i):
    lon,lat=map(math.radians,coords[i])
    return math.cos(lat)*math.cos(lon),math.cos(lat)*math.sin(lon),math.sin(lat)


def length(a,b):
    return math.dist(direction(a),direction(b))


def route(ids):
    # Minimum-length open path on the unit sphere (chord cost).
    @lru_cache(None)
    def dp(i,left):
        if not left:
            return 0,(i,)
        return min((length(i,j)+cost,(i,)+path) for j in sorted(left)
                   for cost,path in [dp(j,left-{j})])
    return list(min(dp(i,frozenset(ids)-{i}) for i in ids)[1])


def pl_active(pl,j,pulse):
    return pl[j-1][0]>=0 and (pl[j][2]-pl[j][1])*10>pulse[1]


def prepare(name,plans,duration,pulse=None):
    folder=core/name
    folder.mkdir(exist_ok=True)
    for p in team.glob('*.txt'):
        if p.name!='Inp_Cmd.txt':shutil.copyfile(p,folder/p.name)
    s=folder/'Inp_Sim.txt'
    s.write_text(s.read_text().replace('46800.0 0.1',f'{duration}.0 0.1'))
    with (folder/'plan.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['sc','goal','start_s','stop_s'])
        w.writerows(sorted(((k,g,a,b) for k,pl in enumerate(plans) for g,a,b in pl if g>=0),key=lambda r:(r[2],r[0])))
    with (folder/'Inp_Cmd.txt').open('w') as f:
        f.write('<<<< 42 Command Script >>>>\n')
        pos=[0]*4
        for t in range(1,duration):
            tasks=[]
            for k,pl in enumerate(plans):
                if t>=pl[pos[k]][2]:pos[k]+=1
                g,a,b=pl[pos[k]]
                if t==a and (pos[k]==0 or (pl[pos[k]-1][0]<0)!=(g<0)):
                    tag='SUN_FSW' if g<0 else 'POINT_FSW'
                    f.write(f'{t}.0 SC[{k}] FswTag = {tag}\n')
                if g>=0:tasks.append((k,g,a,b))
            for deci in '02468':
                for k,g,a,b in tasks:
                    j=pos[k]
                    if pulse and j and b-a<100 and pl_active(plans[k],j,pulse):
                        rel=(t-a)*10+int(deci)
                        if pulse[0]<=rel<pulse[1]:g=plans[k][j-1][0]
                    f.write(f'{t}.{deci} Point SC[{k}].B[0] Primary Vector [0 0 1] at GroundStation[{g}]\n')
        f.write('EOF\n')
    return folder

def run(folder,meter=False):
    exe=core/('42audit.exe' if meter else '42sh.exe')
    subprocess.run([exe,folder.name],cwd=core,stdout=subprocess.DEVNULL,check=True,timeout=900)


def measure(folder,k,pl,pulse=None):
    """Longest uninterrupted run per task, excluding changes and braking commands."""
    with (folder/f'latlng_SC{k}.42').open() as f:
        t=0
        for j,(g,a,b) in enumerate(pl):
            if pulse and j and g>=0 and b-a<100 and pl_active(pl,j,pulse):
                a+=pulse[1]/10
            # The first eligible sample is at least 0.3 s after a command.
            while t<round(a*10)+2:
                next(f)
                t+=1
            if g<0:continue
            lon,lat=coords[g];stop=b*10-1
            start=best=streak=0;worst=0.;peak=0.
            while t<stop:
                stamp,x,y=map(float,next(f).split());t+=1
                if abs(stamp-1797678000-t/10)>.001:raise ValueError('missing timestamp')
                h=math.sin(math.radians(lat-x)*.5)**2+math.cos(math.radians(lat))*math.cos(math.radians(x))*math.sin(math.radians(lon-y)*.5)**2
                if h<=math.sin(11/12800)**2:
                    streak+=1;peak=max(peak,h)
                    if streak>best:
                        start=t-streak+1;best=streak;worst=peak
                else:streak=0;peak=0.
            yield g,a,b,start,best,12800*math.asin(math.sqrt(worst))
# Brief return to the preceding target to damp the stock PD transient.
# Only the subsequent hold counts. Units: 0.1 s.
pulse=(324,334)


def readplan(d):
    plans=[[] for _ in range(4)]
    for row in csv.DictReader((d/'plan.csv').open()):
        plans[int(row['sc'])].append(tuple(int(row[key]) for key in ('goal','start_s','stop_s')))
    return plans


def schedule(probes,choices):
    """Cover every assigned city before alternating two nearby targets."""
    plans=[]
    for k,(pair,dt) in enumerate(choices):
        pl=probes[k][:10]
        t=pl[-1][2]
        prev=pl[-1][0]
        first=True
        while t<end:
            g=pair[1] if prev==pair[0] else pair[0]
            b=min(end,t+(180 if first else dt))
            pl.append((g,t,b))
            t=b;prev=g;first=False
        plans.append(pl)
    return plans

def trial_routes():
    routes=[]
    for k in range(4):
        # use nearby land targets seen at high elevation
        ids=groups[2] if k==0 else groups[k]
        pairs=sorted(combinations(ids,2),key=lambda p:length(*p))[:4]
        routes.append(pairs)
    return routes


def race(probes,dt,name):
    """Try 17 changes per candidate pair. Penalize both misses and long slots."""
    plans=[]
    for k,pairs in enumerate(trial_routes()):
        pl=probes[k][:10]
        t=pl[-1][2]
        for pair in pairs:
            for j in range(18):
                delta=180 if j==0 else dt
                pl.append((pair[j%2],t,t+delta)); t+=delta
        plans.append(pl)
    d=prepare(name,plans,t,pulse);run(d)
    scores=[]
    for k,pl in enumerate(plans):
        data=list(measure(d,k,pl,pulse))
        ranking=[]
        for i in range(10,len(data),18):
            last=data[i][0];n_ok=0
            for g,a,b,s,n,e in data[i+1:i+18]:
                if n>=101 and g!=last:
                    last=g;n_ok+=1
            ranking.append((n_ok/dt,n_ok,dt,[data[i][0],data[i+1][0]]))
        scores.append(ranking)
    return scores


def optimize(probes):
    from concurrent.futures import ThreadPoolExecutor
    from itertools import product
    with ThreadPoolExecutor(3) as pool:
        results=list(pool.map(lambda dt:race(probes,dt,'RunTiming'+str(dt)),(46,50,54)))
    top=[[v for r in results for v in r[k]] for k in range(4)]
    best=max((sum(v[0] for v in combo),combo) for combo in product(*top) if len(set(j for v in combo for j in v[3]))==8)[1]
    return [(v[3],v[2]) for v in best],results


def normals(folder):
    # Maximise the lowest incident cosine over the main observation arc.
    # This is a planning heuristic only. Final acceptance uses SPSModel.
    traces=[[] for _ in range(4)]
    for t,k,x,y,z in csv.reader((folder/'sun.csv').open()):
        if int(t)>=23000 and int(t)%600==0:
            traces[int(k)].append((float(x),float(y),float(z)))
    out=[]
    for trace in traces:
        if len(trace)<700:raise ValueError('incomplete solar trace')
        def metric(v):
            a,b,c=v
            return min(a*x+b*y+c*z for x,y,z in trace)
        def grid():
            for i in range(2000):
                z=(i+.5)/1000-1
                u=math.sqrt(1-z*z);phi=i*2.39996323
                yield [round(u*math.cos(phi),9),round(u*math.sin(phi),9),round(z,9)]
        out.append(max(grid(),key=metric))
    return out


def apply_panels(d,normal):
    for k,v in enumerate(normal):
        p=d/f'SPS_Simple{k+1}.txt'
        lines=p.read_text().splitlines()
        idx=next(i for i,s in enumerate(lines) if 'Normal Axis expressed' in s)
        lines[idx]=' '.join(map(str,v))+'  ! Normal Axis expressed in Body Frame'
        p.write_text('\n'.join(lines)+'\n')


def opening(slots=(300,200)):
    plans=[]
    for ids in groups:
        t=1;pl=[]
        for i,g in enumerate(route(ids)):
            dt=slots[int(i>0)];pl.append((g,t,t+dt));t+=dt
        plans.append(pl)
    return plans


def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
    return h.digest()


def clock(t):
    s=t//10+39600
    return f'{s//3600:02}:{s//60%60:02}:{s%60:02}.{t%10}'


def check(ok,reason):
    if not ok:raise ValueError(reason)


def evaluate(d,clean=None):
    """Score at most once per slot. Reject back-to-back successes on one city."""
    if clean:
        for name in [p.name for p in team.iterdir() if p.is_file() and p.suffix in ('.txt','.csv')]+['CsgFlightData.json']+[
                f'{kind}_SC{k}.42' for k in range(4) for kind in ('bodyAxisL','pVecL','latlng')]:
            check(digest(clean/name)==digest(d/name),'stock mismatch: '+name)
    import re
    check(len(re.findall(r'"eclTime"\s*:\s*\[\s*\]',(d/'CsgFlightData.json').read_text()))==4,'eclipse')
    plans=readplan(d)
    events=[];lost=[0]*4
    for k,pl in enumerate(plans):
        last=None
        for g,a,b,s,n,e in measure(clean or d,k,pl,pulse):
            if n<101 or g==last:
                lost[k]+=1
                continue
            events.append([s,s+100,k,g,n,e,0.,0.,0])
            last=g
    events.sort()
    city_end={}
    by_sc=[[] for _ in range(4)]
    for v in events:
        s,b,k,g=v[:4]
        check(s>city_end.get(g,0),'overlap')
        city_end[g]=b
        by_sc[k].append(v)
    check(len({v[3] for v in events[:40]})==40,'incomplete first sweep')
    mins=[100.]*4
    indexes=[0]*4
    with (d/'audit.csv').open() as f:
        next(f)
        for i,line in enumerate(f):
            t,k,soc,minimum,dark,count,nadir,el=line.strip().split(',')
            k=int(k);t=int(t)
            check(k==i%4 and t==i//4+1 and t==int(count) and int(dark)==0,'telemetry')
            mins[k]=min(mins[k],float(minimum))
            j=indexes[k]
            if j<len(by_sc[k]):
                v=by_sc[k][j]
                if v[0]<=t<=v[1]:
                    check(0<=float(nadir)<=35 and float(el)>0,'angles')
                    v[6]=max(v[6],float(nadir))
                    if t==v[1]:indexes[k]+=1
        check(i+1==end*10*4,'missing samples')
    check(min(mins)>=10,'battery '+str(mins))
    for k,rows in enumerate(by_sc):
        check(indexes[k]==len(rows),'missing angle')
        j=0
        with ((clean or d)/f'bodyAxisL_SC{k}.42').open() as f, ((clean or d)/f'pVecL_SC{k}.42').open() as g:
            for t,(x,y) in enumerate(zip(f,g,strict=True),1):
                if j==len(rows):break
                v=rows[j]
                if t<v[0]:continue
                xx,*a=map(float,x.split());yy,*b=map(float,y.split())
                check(xx==yy and abs(xx-1797678000-t/10)<.001,'vector sync')
                prod=sum(z*w for z,w in zip(a,b))/(math.hypot(*a)*math.hypot(*b))
                v[7]=max(v[7],math.degrees(math.acos(max(-1,min(1,prod)))))
                v[8]+=1
                if t==v[1]:
                    check(v[8]==101,'incomplete exposure')
                    j+=1
        check(j==len(rows),'vectors')
    cities=(team/'Inp_Sim.txt').read_text().split('! Number of Ground Stations')[1].splitlines()[1:41]
    with (d/'visits.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['visit','sc','id','city','start_UTC','end_UTC','best_hold_s','hold_error_bound_km','nadir_deg','camera_deg'])
        for i,(s,b,k,g,n,e,nd,angle,_) in enumerate(events,1):
            w.writerow([i,k,g,cities[g].split('"')[1],clock(s),clock(b),(n-1)/10,round(e,7),nd,round(angle,8)])
    summary=dict(total=len(events),unique=len(city_end),repeats=len(events)-len(city_end),
        by_sc=list(map(len,by_sc)),rejected=lost,min_soc=mins,first_sweep_utc=clock(events[39][1]),
        max_error_bound_km=max(v[5] for v in events),max_nadir=max(v[6] for v in events),
        checked_pairs=101*len(events),matched_stock=bool(clean))
    (d/'score.json').write_text(json.dumps(summary,indent=2))
    print(d.name,summary,flush=True)
    return summary
out=here.parent/'outputs'/'student-auto'

def select_opening():
    # Pilot run uses conservative slots. Round measured acquisition times up
    # to the next 50 s for the start and the following nine turns separately.
    pilot=opening()
    d=prepare('RunPilot',pilot,2101)
    run(d)
    need=[0,0]
    for k,pl in enumerate(pilot):
        for j,(_,a,b,s,n,e) in enumerate(measure(d,k,pl)):
            check(n>=101,'pilot missed a target; increase pilot slots')
            need[int(j>0)]=max(need[int(j>0)],s/10-a+10)
    return [int(math.ceil(t/50)*50) for t in need]

def design():
    print('1/3 Optimizing the order and initial time slots',flush=True)
    slots=select_opening()
    print('2/3 Testing pairs and times on 42sh',slots,flush=True)
    choices,tests=optimize(opening(slots))
    print('3/3 Selecting fixed panel normals from the solar calibration',flush=True)
    normal=normals(out)
    info={'slots':slots,'pairs':choices,'normals':normal,'trials':tests}
    (core/'RunPilot'/'design.json').write_text(json.dumps(info,indent=2))
    return info

def mix(scores):
    # Independent per-satellite choice, then verify the combination from scratch.
    return [4 if scores['Steady']['by_sc'][k]>scores['Fast']['by_sc'][k] else 0 for k in range(4)]


def make(info,margin,name):
    extra=margin if isinstance(margin,list) else [margin]*4
    choices=[(pair,dt+add) for (pair,dt),add in zip(info['pairs'],extra)]
    pl=schedule(opening(info['slots']),choices)
    d=prepare(name,pl,end,pulse)
    apply_panels(d,info['normals'])
    return d

def stock_and_check(info,margin,tag):
    from concurrent.futures import ThreadPoolExecutor
    d=make(info,margin,'Run'+tag)
    clean=make(info,margin,'Run'+tag+'Stock')
    print('Running stock 42sh and separate audit. This takes several minutes.',flush=True)
    with ThreadPoolExecutor(2) as pool:
        a=pool.submit(run,clean)
        b=pool.submit(run,d,True)
        a.result();b.result()
    return evaluate(d,clean)

def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['search','run','check','generate','calibrate'])
    args=parser.parse_args()
    if args.action=='calibrate':
        # Isolated preliminary trajectory to sample sun direction. Never scored.
        pairs=[([16,15],45),([35,38],47),([18,19],45),([25,27],45)]
        folder=prepare('RunSolar',schedule(opening(),pairs),end,pulse)
        run(folder,True)
        print('Calibration saved at',folder/'sun.csv')
        return
    if args.action=='search':
        info=design()
        scores={}
        for tag,margin in [('Fast',0),('Steady',4)]:
            try:
                scores[tag]=stock_and_check(info,margin,tag)
            except ValueError as exc:
                print(tag,'rejected:',exc)
        check(scores,'No eligible variant')
        if len(scores)==2:
            info['mixed']=mix(scores)
            try:
                scores['Mixed']=stock_and_check(info,info['mixed'],'Mixed')
            except ValueError as exc:
                print('Mixed rejected:',exc)
        info['winner']=max(scores,key=lambda key:scores[key]['total'])
        (core/'RunPilot'/'design.json').write_text(json.dumps(info,indent=2))
        print('Best verified run:',info['winner'],scores[info['winner']]['total'])
        return
    info=json.loads((out/'design.json').read_text())
    tag=info['winner']
    margin=info['mixed'] if tag=='Mixed' else (0 if tag=='Fast' else 4)
    if args.action=='generate':
        print(make(info,margin,'RunAuto'))
    elif args.action=='run':
        stock_and_check(info,margin,'Auto')
    else:
        if (core/'RunAuto'/'audit.csv').exists():
            tag='Auto'
        evaluate(core/('Run'+tag),core/('Run'+tag+'Stock'))

if __name__=='__main__':
    main()
