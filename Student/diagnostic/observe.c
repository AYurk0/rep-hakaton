/* Optional read-only audit. Not included in the stock simulator. */
#include "42.h"
#include "SPSModel.h"
extern void __real_ExtReport(void);
void __wrap_ExtReport(void){
    static FILE *out,*sun;
    static double min[4]={1e6,1e6,1e6,1e6};
    static long dark[4],samples[4];
    __real_ExtReport();
    if(SimTime>STOPTIME+0.01)return;
    if(!out) {
        sun=FileOpen(InOutPath,"sun.csv","w");
        out=FileOpen(InOutPath,"audit.csv","w");
        fprintf(out,"tick,sc,soc,min_soc,dark_samples,samples,nadir_deg,elevation_deg\n");
    }
    long t=lround(10*SimTime);
    for(int k=0;k<Nsc;k++){
        struct SCType *s=&SC[k];
        float soc;
        if(Nsc>4 || getSpsSoc(s,&soc)!=1 || !isfinite(soc)) exit(2);
        min[k]=fmin(min[k],soc*100);
        dark[k]+=!!s->Eclipse;
        samples[k]++;
        if(t%100==0) fprintf(sun,"%ld,%d,%.8f,%.8f,%.8f\n",t,k,s->svb[0],s->svb[1],s->svb[2]);
        {
            double r[3],g[3],u[3],angle=-1,el=-90;
            MxV(World[EARTH].CWN,s->PosN,r);
            for(int j=0;j<3;j++) g[j]=s->AC.Cmd.PriVec.W[j];
            if(MAGV(g)>1e6){
                for(int j=0;j<3;j++) u[j]=g[j]-r[j];
                UNITV(u); UNITV(r); UNITV(g);
                angle=acos(-VoV(u,r))*R2D;
                el=asin(-VoV(u,g))*R2D;
            }
            fprintf(out,"%ld,%d,%.7f,%.7f,%ld,%ld,%.7f,%.7f\n",t,k,soc*100,min[k],dark[k],samples[k],angle,el);
        }
    }
}
