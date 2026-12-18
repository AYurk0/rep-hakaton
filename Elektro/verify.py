"""Optional independent check of CSV rows. Only the Python 3 standard library."""
import csv
import sys
from pathlib import Path
from collections import defaultdict
from datetime import datetime

root = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/"42core"/"ElektroRun"

def read(name):
    with (root/name).open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))

def ticks(time):
    d = datetime.strptime(time, "%H:%M:%S.%f")
    return ((d.hour-11)*3600+d.minute*60+d.second)*10+d.microsecond//100000

def require(condition, msg):
    if not condition:
        raise ValueError(msg)

groups=defaultdict(list)
for row in read("samples.csv"):
    groups[int(row["id"])].append(row)
rows=read("result.csv")
require(len(rows)==40 and {int(r['id']) for r in rows}==set(groups)==set(range(40)), "target IDs")
power=read("summary.csv")
require(len(power)==2 and {r["satellite"] for r in power}=={"4","5"}, "satellite IDs")
for r in power:
    require(int(r["samples"])==468001 and int(r["eclipse_samples"])==0, "time or eclipse")
    require(10<=float(r["min_soc_pct"])<=100 and float(r["min_audit_pct"])>=10, "battery")
    require(float(r["max_H_Nms"])<=5 and float(r["max_torque_Nm"])<=0.14,"wheels")
seen=set()
for r in rows:
    id_=int(r["id"])
    group=groups[id_]
    require(len(group)==1200 and r['scheduled_ok']=='1', r["city"])
    a,b=ticks(r["from_UTC"]),ticks(r["to_UTC"])
    require(0<=a<b<468000 and b-a==500, "window")
    worst=0
    longest=run=0
    for i,rec in enumerate(group):
        t=round(float(rec["seconds"])*10)
        require(t==a-600+i and rec["satellite"]==r["satellite"], "time or satellite")
        error=float(rec["error_km"])
        ok=(0<=error<=11 and 0<=float(rec["nadir_deg"])<=35 and
            float(rec["elevation_deg"])>0 and rec["eclipse"]=="0" and float(rec["soc_pct"])>=10)
        require(ok==bool(int(rec["valid"])), "score flag")
        run=run+1 if ok else 0
        longest=max(run,longest)
        if a<=t<=b:
            key=(r['satellite'],t)
            require(ok and key not in seen, r["city"]+" conflict or loss of lock")
            seen.add(key)
            worst=max(worst,error)
    require(abs(worst-float(r["max_error_km"]))<1e-7, "error summary")
    require(longest>=101 and longest-1==round(10*float(r["longest_s"])), "hold")
require(len(seen)==40*501, "number of observations")
print("PASS: 40 distinct targets, 20040 exposure samples, no scheduling conflicts.")

# Independently intersect the recorded camera axis with the 42 Earth sphere.
import json
import math

def dot(u, v):
    return sum(x*y for x,y in zip(u,v))

def unit(v):
    length = math.hypot(*v)
    return [x/length for x in v]

schedule = {}
for r in rows:
    lon, lat = map(math.radians, (float(r["lon"]), float(r["lat"])))
    point = [math.cos(lat)*math.cos(lon), math.cos(lat)*math.sin(lon), math.sin(lat)]
    for t in range(ticks(r["from_UTC"]), ticks(r["to_UTC"])+1):
        schedule.setdefault(t, []).append((int(r["satellite"]), point))

worst_km = 0
with (root/"replay.js").open() as stream:
    for line in stream:
        if line.startswith("];"):
            break
        if not line.startswith("["):
            continue
        frame = json.loads(line.rstrip().rstrip(","))
        for satellite, point in schedule.pop(frame[0], []):
            j = 1 + (5-satellite)*10
            pos = frame[j:j+3]
            axis = unit(frame[j+3:j+6])
            direction = unit([a-b for a,b in zip(point,pos)])
            require(-dot(unit(pos),direction) >= math.cos(math.radians(35)), "nadir")
            projection = -dot(pos,axis)
            distance = projection - math.sqrt(projection**2-dot(pos,pos)+1)
            require(distance>0, "intersection behind camera")
            hit = [x+distance*y for x,y in zip(pos,axis)]
            error = 2*6378.145*math.asin(math.dist(hit,point)/2)
            require(error<=11, "camera miss")
            worst_km = max(worst_km,error)
require(not schedule, "missing frames")
print(f"Reconstructed maximum error from recorded axes: {1000*worst_km:.2f} m")
