/* Orbit42 | 19 Dec 2026. Units inside 42: SI, radians, seconds from 11 UTC. */
#include "42.h"
extern void MapCmdsToActuators(struct SCType *S);
extern double BatteryPercent(struct SCType *S,double *pin,double *pout);

enum { NS=4, NT=40, TICKS=468000 };
static const int sat[NS]={5,4,3,9};
static const double damp=4.0, brake=1.35;
static int cursor[NS],started[NT];
static const int order[NS][10]={
    {9,8,7,6,3,5,4,2,1,0},
    {37,33,32,31,30,34,39,35,38,36},
    {10,11,12,16,15,14,13,17,18,19},
    {20,21,29,23,26,22,24,25,27,28}
};
typedef struct {
    double previous[3][3],minSoc,shadowSoc,minShadow,peakH,peakT;
    int previousId,eclipseTicks;
} Vehicle;
typedef struct { int length,begin; double maxErr,maxAngle,minElev,minSoc; } Hold;
static Vehicle state[NS];
static Hold live[NT],best[NT];
static FILE *power,*samples,*replay;
static int ticks;
static int target(int s,int t);
static double pointingError[NS];
/* Earth-fixed position (Earth radii), camera +Z, panel +X and battery. */
static void recordFrame(double *charges){
    if(ticks%100 && ticks>6000) return;
    fprintf(replay,"[%d",ticks);
    for(int k=0;k<NS;k++){
        struct SCType *s=&SC[k];
        double r[3],camera[3],panel[3];
        MxV(World[EARTH].CWN,s->PosN,r);
        MxV(World[EARTH].CWN,s->B[0].CN[2],camera);
        MxV(World[EARTH].CWN,s->B[0].CN[0],panel);
        for(int j=0;j<3;j++) fprintf(replay,",%.9f",r[j]/World[EARTH].rad);
        for(int j=0;j<3;j++) fprintf(replay,",%.9f",camera[j]);
        for(int j=0;j<3;j++) fprintf(replay,",%.9f",panel[j]);
        fprintf(replay,",%.4f",charges[k]);
    }
    for(int k=0;k<NS;k++) fprintf(replay,",%.8f",pointingError[k]);
    fprintf(replay,"],\n");
}
static void check(int ok,const char *msg){
    if (!ok) { fprintf(stderr,"Orbit42: %s (t=%.1f)\n",msg,SimTime); exit(2); }
}
static double clip(double x,double m){return x>m?m:(x< -m?-m:x);}
static int target(int s,int t){
    return cursor[s]<10?order[s][cursor[s]]:-1;
}
static void reference(struct SCType *s,int id,double c[3][3]){
    double g[3];
    if(id>=0) {
        MTxV(World[EARTH].CWN,GroundStation[id].PosW,g);
        for(int i=0;i<3;i++) c[2][i]=g[i]-s->PosN[i];
        UNITV(c[2]); /* camera +Z */
        /* Parallel transport of +X from initial attitude, without a commanded roll. */
        static double pole[NS][3];
        double *x=pole[s->ID];
        if(MAGV(x)<0.5){
            double *z=s->B[0].CN[2], *old=s->B[0].CN[0];
            double d=VoV(old,c[2])/(1+VoV(z,c[2]));
            for(int j=0;j<3;j++) x[j]=old[j]-d*(z[j]+c[2][j]);
        }
        VxV(c[2],s->ID>=2?s->svn:x,c[1]); UNITV(c[1]);
        VxV(c[1],c[2],c[0]); /* fixed roll reference during imaging */
    } else {
        CopyUnitV(s->svn,c[0]);
        for(int i=0;i<3;i++) g[i]=-s->PosN[i];
        VxV(g,c[0],c[1]); UNITV(c[1]);
        VxV(c[0],c[1],c[2]);
    }
}
/* 42shell callback. Replace the passive logic with a sampled wheel controller.
   Only AC.Whl[].Tcmd is set. Body attitude and states come from OneBodyRK4. */
void teamControl(struct SCType *s){
    check(Nsc==NS && Ngnd==NT && s->ID>=0 && s->ID<NS && s->Nw==3,"Unexpected scenario");
    if(++s->FswSampleCounter>=s->FswMaxCounter){
        s->FswSampleCounter=0;
        int id=target(s->ID,(int)lround(SimTime*10));
        Vehicle *v=&state[s->ID];
        struct BodyType *b=&s->B[0];
        double c[3][3],d[3][3],q[4],omega[3]={0},h[3],gy[3];
        reference(s,id,c);
        if(SimTime>0 && v->previousId==id){
            /* From the moving reference triad, estimate inertial spin. */
            double w[3]={0};
            for(int j=0;j<3;j++){
                double a[3]; VxV(v->previous[j],c[j],a);
                for(int k=0;k<3;k++) w[k]+=a[k]/(2*s->FswSampleTime);
            }
            MxV(b->CN,w,omega);
        }
        memcpy(v->previous,c,sizeof c); v->previousId=id;
        MxMT(c,b->CN,d); C2Q(d,q);
        MxV(b->I,b->wn,h);
        for(int i=0;i<3;i++) h[i]+=s->Whl[i].H;
        VxV(b->wn,h,gy);
        for(int i=0;i<3;i++){
            double e=(q[3]<0?-2:2)*q[i];
            double acc=s->Whl[i].Tmax/b->I[i][i];
            double speed=fmin(0.115,sqrt(brake*acc*fabs(e)));
            double wcmd=omega[i]+clip((s->ID==2?1.25:1.45)*e,speed);
            double torque=b->I[i][i]*damp*(wcmd-b->wn[i])+gy[i];
            s->AC.Whl[i].Tcmd=-clip(torque,s->Whl[i].Tmax);
        }
    }
    MapCmdsToActuators(s);
}
static double battery(int k){
    Vehicle *v=&state[k]; struct SCType *s=&SC[k];
    double pin=0,pout=0,soc=BatteryPercent(s,&pin,&pout);
    check(isfinite(soc)&&soc>=0&&isfinite(pin)&&isfinite(pout),"Missing or invalid SPS");
    /* Shadow calculation uses the uploaded 27 V, 5.1 Ah, 1 A charge limit.
       Count all consumption, even if the requested discharge exceeds 1 A. */
    if(!ticks) v->minSoc=v->minShadow=v->shadowSoc=soc;
    else {
        double net=fmin(pin-pout,27.0);
        v->shadowSoc=fmin(100,v->shadowSoc+100*DTSIM*(net/(27*5.1*3600)-0.01/(30*86400)));
    }
    v->minShadow=fmin(v->minShadow,v->shadowSoc);
    v->minSoc=fmin(v->minSoc,soc);
    v->eclipseTicks+=!!s->Eclipse;
    for(int j=0;j<3;j++){
        v->peakH=fmax(v->peakH,fabs(s->Whl[j].H));
        v->peakT=fmax(v->peakT,fabs(s->Whl[j].Trq));
    }
    if(ticks%100==0 || ticks<1200)
        fprintf(power,"%.1f,%d,%.8f,%.8f,%.4f,%.4f,%ld\n",SimTime,sat[k],soc,v->shadowSoc,pin,pout,(long)s->Eclipse);
    return soc;
}
void startAudit(void){
    check(fabs(DTSIM-.1)<1e-8 && STOPTIME==46800 && UTC.Year==2026 && UTC.Month==12 &&
          UTC.Day==19 && UTC.Hour==11 && UTC.Minute==0 && fabs(UTC.Second)<.01,"Check date, step and duration");
    power=FileOpen(InOutPath,"power.csv","w");
    samples=FileOpen(InOutPath,"samples.csv","w");
    fprintf(power,"seconds,satellite,soc_pct,audit_pct,input_W,load_W,eclipse\n");
    fprintf(samples,"seconds,satellite,id,error_km,nadir_deg,elevation_deg,eclipse,soc_pct,valid\n");
    replay=FileOpen(InOutPath,"replay.js","w");
    fprintf(replay,"const frames42=[\n");
    double charges[NS];
    for(int k=0;k<NS;k++) charges[k]=battery(k);
    recordFrame(charges);
}
static void observe(int k,int id,double soc){
    struct SCType *s=&SC[k];
    if(!started[id]) started[id]=ticks;
    double r[3],a[3],l[3],x[3],cross[3],*g=GroundStation[id].PosW;
    double R=World[EARTH].rad;
    MxV(World[EARTH].CWN,s->PosN,r);
    MxV(World[EARTH].CWN,s->B[0].CN[2],a); UNITV(a);
    for(int j=0;j<3;j++) l[j]=g[j]-r[j];
    UNITV(l);
    double angle=R2D*acos(clip(-VoV(l,r)/MAGV(r),1));
    double elev=R2D*asin(clip(-VoV(l,g)/R,1));
    /* Only the first forward intersection can be seen by the camera. */
    double b=VoV(r,a),disc=b*b-VoV(r,r)+R*R,err=-1;
    if(b<0 && disc>=0){
        double range=-b-sqrt(disc);
        for(int j=0;j<3;j++) x[j]=r[j]+range*a[j];
        VxV(x,g,cross);
        err=0.001*R*atan2(MAGV(cross),VoV(x,g));
    }
    int ok=err>=0 && err<=11 && elev>0 && angle<=35 && !s->Eclipse && soc>=10;
    pointingError[k]=err;
    fprintf(samples,"%.1f,%d,%d,%.9f,%.8f,%.8f,%ld,%.7f,%d\n",
            SimTime,sat[k],id,err,angle,elev,(long)s->Eclipse,soc,ok);
    Hold *h=&live[id];
    if(!ok){h->length=0;return;}
    if(!h->length || h->begin+h->length!=ticks) *h=(Hold){0,ticks,0,0,90,1e6};
    h->length++; h->maxErr=fmax(err,h->maxErr); h->maxAngle=fmax(angle,h->maxAngle);
    h->minElev=fmin(elev,h->minElev); h->minSoc=fmin(soc,h->minSoc);
    if(h->length>best[id].length) best[id]=*h;
}
static void utcString(int tick,char *buf){
    int t=tick/10+39600;
    sprintf(buf,"%02d:%02d:%02d.%d",t/3600,t/60%60,t%60,tick%10);
}
static void finish(void){
    fprintf(replay,"];\nconst targets42=[\n");
    check(!ferror(samples)&&!ferror(power),"Telemetry write failed");
    fclose(samples); fclose(power);
    FILE *f=FileOpen(InOutPath,"result.csv","w");
    FILE *stats=FileOpen(InOutPath,"summary.csv","w");
    fprintf(stats,"satellite,min_soc_pct,min_audit_pct,max_H_Nms,max_torque_Nm,eclipse_samples,samples\n");
    int n=0,valid=1;
    for(int k=0;k<NS;k++){
        Vehicle v=state[k];
        fprintf(stats,"%d,%.7f,%.7f,%.7f,%.7f,%d,%d\n",sat[k],v.minSoc,v.minShadow,v.peakH,v.peakT,v.eclipseTicks,ticks+1);
        valid &= v.minSoc>=10 && v.minShadow>=10 && v.peakH<=5.000001 && v.peakT<=0.140001;
    }
    fprintf(f,"id,city,lon,lat,satellite,from_UTC,to_UTC,hold_s,max_error_km,max_nadir_deg,min_elevation_deg,min_soc_pct,pass,longest_s,acquired\n");
    for(int id=0;id<NT;id++){
        Hold h=best[id]; int acquired=h.length>=101; char start[24]="-",end[24]="-";
        int dt=h.length?h.length-1:0;
        if(h.length){utcString(h.begin,start);utcString(h.begin+dt,end);}
        int pass=valid && dt>=100;
        int k=0,slot=0;
        while(k<NS && order[k][slot]!=id) if(++slot==10){k++;slot=0;}
        check(k<NS,"Missing target");
        fprintf(replay,"[%d,\"%s\",%.8f,%.8f,%d,%d,%d,%d,%d],\n",
                id,GroundStation[id].Label,GroundStation[id].lng,GroundStation[id].lat,
                k,started[id],h.begin,h.begin+dt,pass);
        n+=pass;
        fprintf(f,"%d,%s,%.0f,%.0f,%d,%s,%s,%.1f,%.7f,%.6f,%.6f,%.6f,%d,%.1f,%d\n",
            id,GroundStation[id].Label,GroundStation[id].lng,GroundStation[id].lat,sat[k],
            start,end,dt*.1,h.maxErr,h.maxAngle,h.minElev,h.minSoc,pass,best[id].length?(best[id].length-1)*.1:0.,acquired);
    }
    fprintf(replay,"];\n");
    check(!ferror(replay) && fclose(replay)==0,"Replay write failed");
    check(!ferror(stats)&&!ferror(f),"Report write failed");
    fclose(stats);fclose(f);
    printf("%s %d/40\n",n==40?"PASS":"CHECK",n);
}
void stepAudit(void){
    ++ticks; check(lround(SimTime*10)==ticks,"Nonuniform time");
    double charges[NS];
    for(int k=0;k<NS;k++){
        double soc=battery(k);
        charges[k]=soc;
        int id=target(k,ticks);
        if(id>=0) observe(k,id,soc);
    }
    recordFrame(charges);
    for(int k=0;k<NS;k++){
        int id=target(k,ticks);
        if(id>=0 && live[id].length>=101) cursor[k]++;
    }
    if(ticks%4680==0) printf("PROGRESS %d\n",ticks/4680);
    if(ticks==TICKS) finish();
}

int elektroGoal(int index){
    return target(index,(int)lround(SimTime*10));
}
