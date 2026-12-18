/* Compile the stock power model here so its private state is readable
 * after each step. The controller never writes battery state. */
#include "../42dev/SPSModel.c"
#include "../42dev/report+/Interface.h"

extern void startAudit(void);
extern void stepAudit(void);

double BatteryPercent(struct SCType *sc, double *pin, double *pout)
{
    SupplyPowerSystemType *s = getScSps(sc);
    if (!s || s->Nbt != 1 || s->Nsp != 1 || s->Bat[0].NomCap <= 0) return -1;
    *pin = s->InPt;
    *pout = s->OutPt;
    return 100 * s->Bat[0].CurCap / s->Bat[0].NomCap;
}

void teamStart(void)
{
    initExtReport();
    startAudit();
}

void teamStep(void)
{
    ExtReport();
    /* HAKATON calls the report once more at STOPTIME + DTSIM. */
    if (SimTime <= STOPTIME) stepAudit();
}
