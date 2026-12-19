"""Check native 42shell reports. Usage: python Student/check.py Clean Meter"""
import sys,csv,math,hashlib
from pathlib import Path
from itertools import islice
base=Path(__file__).resolve().parents[1]/'42core'
d=base/sys.argv[1]
other=base/sys.argv[2] if len(sys.argv)>2 else None
def check(ok,why):
    if not ok: raise ValueError(why)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''): h.update(chunk)
    return h.digest()
def utc(t):
    s=t//10+39600
    return f'{s//3600:02}:{s//60%60:02}:{s%60:02}.{t%10}'
def distance(a,b,x,y):
    # Upper bound on WGS84 surface distance: both curvature radii < 6400 km.
    h=math.sin(math.radians(a-x)/2)**2+math.cos(math.radians(a))*math.cos(math.radians(x))*math.sin(math.radians(b-y)/2)**2
    return 12800*math.asin(math.sqrt(min(1,h)))
def angle(a,b):
    f=sum(x*y for x,y in zip(a,b))/(math.hypot(*a)*math.hypot(*b))
    return math.degrees(math.acos(max(-1,min(1,f))))
plan=[tuple(map(int,r)) for r in list(csv.reader((d/'plan.csv').read_text().splitlines()))[1:]]
fleet=sorted({k for k,*_ in plan})
config=(d/'Inp_Sim.txt').read_text()
duration=round(float(config.splitlines()[3].split()[0])*10)
cities=config.split('! Number of Ground Stations')[1].splitlines()[1:41]
flight=(d/'CsgFlightData.json').read_text()
import re
check(len(re.findall(r'"eclTime"\s*:\s*\[\s*\]',flight))==len(fleet),'check eclipse intervals')
end=max(b for k,g,a,b in plan)*10
power={}; audit={}
if other:
    for k in fleet:
        for kind in ('pVecL','bodyAxisL','latlng'):
            n=f'{kind}_SC{k}.42'
            check(digest(d/n)==digest(other/n),n+' differs from diagnostic run')
    with (other/'audit.csv').open() as f:
        for r in csv.DictReader(f):
            t,k=int(r['tick']),int(r['sc'])
            if t==duration:
                check(int(r['samples'])==duration and float(r['min_soc'])>=10 and int(r['dark_samples'])==0,'charge or shadow')
                power[k]=float(r['min_soc'])
            if t<=end:
                audit[k,t]=float(r['nadir_deg']),float(r['elevation_deg'])
    check(len(power)==len(fleet),'incomplete power report')
out=[]
for k in fleet:
    def data(prefix):
        with (d/f'{prefix}_SC{k}.42').open() as f:
            return [tuple(map(float,l.split())) for l in islice(f,end)]
    ll,axis,goal=map(data,('latlng','bodyAxisL','pVecL'))
    for sc,g,start,stop in plan:
        if k!=sc:continue
        row=cities[g];name=row.split('"')[1];lon,lat=map(float,row.split()[2:4])
        longest=[];cur=[];first=None
        for t in range(10*start+3,10*stop):
            stamp,x,y=ll[t-1]
            check(stamp==axis[t-1][0]==goal[t-1][0] and abs(stamp-1797678000-t/10)<.001,'time mismatch')
            err=distance(lat,lon,x,y)
            n,el=audit[k,t] if other else (None,None)
            if err<=11 and (not other or (0<=n<=35 and el>0)):
                cur.append((t,err,angle(axis[t-1][1:],goal[t-1][1:]),n))
                if len(cur)==101 and first is None:first=t
                if len(cur)>len(longest):longest=cur
            else:cur=[]
        check(len(longest)>=101,name+' not held for 10 s')
        window=longest[:101]
        out.append([k,g,name,start,stop,utc(first),utc(window[0][0]),utc(window[-1][0]),round((len(longest)-1)/10,1),
                    round(max(x[1] for x in window),5),round(max(x[2] for x in window),8),
                    round(max(x[3] for x in window),6) if other else '',power.get(k,'')])
check(len({r[1] for r in out})==len(plan),'duplicate')
with (d/'verified.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['sc','id','city','start_s','stop_s','first_lock_end_utc','from_utc','to_utc','longest_s','error_bound_km','angle_deg','nadir_deg','min_battery_pct'])
    w.writerows(out)
print(len(out),'cities, first coverage by',max(r[5] for r in out),'UTC. Shortest best hold',min(r[8] for r in out),'s')
print('Min battery',power if other else 'not checked. Supply the diagnostic directory to check battery and nadir.')

