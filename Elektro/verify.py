"""Audit every exposure against native Report+ vectors and the original limits."""
import csv, math, sys
from pathlib import Path
from collections import Counter
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'42core'/'ElektroRun'
sat=(5,4,3,9)
def require(cond,msg):
    if not cond: raise ValueError(msg)
def rows(name):
    with (root/name).open() as f: return list(csv.DictReader(f))
def tick(s):
    h,m,t=s.split(':')
    return ((int(h)-11)*3600+int(m)*60)*10+round(float(t)*10)
def hit(v,r):
    b=r*v[2]
    d=b*b-r*r+1
    require(b>0 and d>=0,'camera missed Earth')
    u=b-math.sqrt(d)
    return (u*v[0],u*v[1],u*v[2])
power=rows('summary.csv')
require(len(power)==4 and {int(r['satellite']) for r in power}==set(sat),'fleet')
for r in power:
    require(int(r['samples'])==468001 and min(float(r[k]) for k in ('min_soc_pct','min_audit_pct'))>=10,'power')
    require(float(r['max_H_Nms'])<=5.000001 and float(r['max_torque_Nm'])<=.140001,'wheels')
visits=rows('result.csv')
require({int(r['id']) for r in visits[:40]}==set(range(40)),'first pass')
prev={}
ends={}
checks={k:{} for k in sat}
for j,r in enumerate(visits):
    k=int(r['satellite']); i=int(r['id'])
    a,b=tick(r['from_UTC']),tick(r['to_UTC'])
    require(r['pass']=='1' and 0<=i<40 and 0<=a<b<=468000 and b-a==100,'visit')
    require(a>ends.get(k,-1) and a>ends.get(('city',i),-1) and prev.get(k)!=i,'overlap or continuous repeat')
    prev[k]=i
    ends[k]=ends['city',i]=b
    checks[k][a]=[i,j,0,0.,0.,0.]
active={}
with (root/'samples.csv').open() as f:
    next(f)
    for line in f:
        sec,s,i,e,n,el,shadow,soc,valid=line.split(',')
        k=int(s); t=round(float(sec)*10)
        if t in checks[k]: active[k]=checks[k][t]
        if k not in active: continue
        v=active[k]
        require(int(i)==v[0] and checks[k].get(t-v[2]) is v and 0<=float(e)<=11 and 0<=float(n)<=35 and float(el)>0 and shadow=='0' and float(soc)>=10 and int(valid)==1,'geometry')
        v[2]+=1
        v[3]=max(v[3],float(e))
        if v[2]==101:
            require(abs(v[3]-float(visits[v[1]]['max_error_km']))<1e-7,'error summary')
            del active[k]
# Interpolate radius only. The camera and target directions come from .42 at 10 Hz.
import json
radii={}
with (root/'replay.js').open() as f:
    next(f)
    for line in f:
        if line.startswith(']'): break
        data=json.loads(line.strip().rstrip(','))
        radii[data[0]]=[math.hypot(*data[1+10*c:4+10*c]) for c in range(4)]
for c,k in enumerate(sat):
    current=None
    with (root/f'bodyAxisL_SC{c}.42').open() as f, (root/f'pVecL_SC{c}.42').open() as g:
        for x,y in zip(f,g,strict=True):
            tx,*a=x.split(); ty,*p=y.split()
            t=round((float(tx)-1797678000)*10)
            require(tx==ty,'timestamps')
            if t in checks[k]: current=checks[k][t]; start=t; length=0
            if current is None: continue
            require(t==start+length,'gap')
            a=tuple(map(float,a)); p=tuple(map(float,p))
            require(abs(math.hypot(*a)-1)<1e-9 and abs(math.hypot(*p)-1)<1e-9,'unit vectors')
            u=t%5; r=radii[t-u][c]
            if u:r+=(radii[t-u+5][c]-r)*u/5
            error=12756.29*math.asin(math.dist(hit(a,r),hit(p,r))/2)
            require(error<=11,'surface error')
            current[4]=max(current[4],error)
            current[5]=max(current[5],math.degrees(math.acos(max(-1,min(1,sum(m*n for m,n in zip(a,p)))))))
            length+=1
            if length==101:
                require(current[2]==101 and abs(current[3]-current[4])<.001,'inconsistent rays')
                current.append(True)
                current=None
with (root/'angles.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['visit','satellite','city','from_UTC','to_UTC','max_km','max_deg'])
    for k in sat:
        for i,j,n,e,d,angle,done in checks[k].values():
            r=visits[j];w.writerow([j+1,k,r['city'],r['from_UTC'],r['to_UTC'],d,angle])
print('PASS',len(visits),'visits,',len(visits)-40,'repeats, 40 unique,',101*len(visits),'pairs')
print(Counter(r['satellite'] for r in visits))
