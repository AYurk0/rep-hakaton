"""Generate plain 42shell scenarios. Python 3, no dependencies."""
from pathlib import Path
import shutil
base=Path(__file__).resolve().parent
routes=[[9,8,7,6,3,5,4,2,1,0],[37,33,32,31,30,34,39,35,38,36],
        [10,11,12,16,15,14,13,17,18,19],[20,21,29,23,26,22,24,25,27,28]]
assert sorted(sum(routes,[]))==list(range(40))
for name in ['Lesson','Team']:
    one=name=='Lesson'
    folder=base/name
    folder.mkdir(exist_ok=True)
    for p in (base/'template').glob('*.txt'):
        if one and p.name.startswith(('SC_','SPS_','Orb_')) and p.name not in ['SC_Simple1.txt','SPS_Simple1.txt','Orb_5.txt']:continue
        shutil.copyfile(p,folder/p.name)
    fov=folder/'Inp_FOV.txt'
    data=fov.read_text().splitlines()
    n=1 if one else 4
    fields=[data[0],str(n)+' ! Number of FOVs']
    for k in range(n):
        block=data[2:13]
        block[7]=f'{k} 0 ! SC, Body'
        fields+=block
    fov.write_text('\n'.join(fields)+'\n')
    config=folder/'Inp_Sim.txt'
    lines=config.read_text().splitlines()
    lines[3]=('800.0' if one else '46800.0')+' 0.1 ! duration, step'
    if one:
        lines[9:20]=['1 ! orbits',lines[10],lines[14],'1 ! spacecraft',lines[16]]
    config.write_text('\n'.join(lines)+'\n')
    commands=['<<<< 42 Command Script >>>>']
    plan=['sc,goal,start_s,stop_s']
    if one:
        commands+=['1.0 SC[0] FswTag = POINT_FSW',
                   '1.0 Point SC[0].B[0] Primary Vector [0 0 1] at GroundStation[3]',
                   '400.0 Point SC[0].B[0] Primary Vector [0 0 1] at GroundStation[4]']
        plan+=['0,3,1,400','0,4,400,800']
    else:
        commands += [f'1.0 SC[{k}] FswTag = POINT_FSW' for k in range(4)]
        start=1
        for j in range(10):
            stop=start+(320 if j==0 else 180)
            for k,route in enumerate(routes):
                plan.append(f'{k},{route[j]},{start},{stop}')
            # Stock PointOrientation shares pVecW. Refresh each command
            # every FSW period so all four read their own PriVec.
            for tick in range(10*start,10*stop,2):
                for k,route in enumerate(routes):
                    commands.append(f'{tick/10:.1f} Point SC[{k}].B[0] Primary Vector [0 0 1] at GroundStation[{route[j]}]')
            start=stop
        commands += [f'{start}.0 SC[{k}] FswTag = SUN_FSW' for k in range(4)]
    (folder/'Inp_Cmd.txt').write_text('\n'.join(commands)+'\nEOF\n')
    (folder/'plan.csv').write_text('\n'.join(plan)+'\n')

