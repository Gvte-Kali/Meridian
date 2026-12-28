"""Read-only, deterministic compound-interest projections, no market data required."""
from decimal import Decimal as D, localcontext
import re

def decimal_field(value, label, low, high):
    text=str(value).strip().replace(",",".")
    if not re.fullmatch(r"-?[0-9]{1,12}(?:\.[0-9]{1,6})?",text):
        raise ValueError(f"{label} : nombre requis.")
    n=D(text)
    if not D(low)<=n<=D(high):
        raise ValueError(f"{label} : valeur comprise entre {low} et {high}.")
    return n

def project_plan(books, form):
    years=decimal_field(form.get("years",""),"Durée",1,60)
    if years!=years.to_integral_value():
        raise ValueError("Durée : nombre entier d’années.")
    years=int(years)
    inflation=decimal_field(form.get("inflation",""),"Inflation annuelle",-10,30)/100
    goal=decimal_field(form.get("capital_goal","0"),"Objectif",0,10**12)
    if not books or len(books)>50:
        raise ValueError("La projection accepte de 1 à 50 portefeuilles.")
    plans=[]
    with localcontext() as ctx:
        ctx.prec=50
        for b in books:
            key=str(b["id"])
            initial=decimal_field(form.get("initial_"+key,""),"Capital initial — "+b["name"],0,10**12)
            monthly=decimal_field(form.get("monthly_"+key,""),"Versement mensuel — "+b["name"],0,10**9)
            rate=decimal_field(form.get("rate_"+key,""),"Rendement — "+b["name"],-99,100)/100
            plans.append(dict(id=b["id"],name=b["name"],kind=b["kind"],initial=initial,monthly=monthly,rate=rate*100,balance=initial,factor=(1+rate)**(D(1)/12)))
        initial=sum(p["initial"] for p in plans)
        monthly=sum(p["monthly"] for p in plans)
        rows=[]
        reached=0 if goal and initial>=goal else None
        def snapshot(year):
            nominal=sum(p["balance"] for p in plans)
            invested=initial+monthly*12*year
            return dict(year=year,nominal=nominal,real=nominal/(1+inflation)**year,invested=invested,gain=nominal-invested)
        rows.append(snapshot(0))
        for month in range(1,years*12+1):
            for p in plans:
                p["balance"]=p["balance"]*p["factor"]+p["monthly"]
            if goal and reached is None and sum(p["balance"] for p in plans)>=goal:
                reached=month
            if month%12==0:
                rows.append(snapshot(month//12))
        for p in plans:
            p["invested"]=p["initial"]+p["monthly"]*12*years
            p["gain"]=p["balance"]-p["invested"]
            p["real"]=p["balance"]/(1+inflation)**years
            p["weight"]=p["balance"]/rows[-1]["nominal"]*100 if rows[-1]["nominal"] else D(0)
            p["return_pct"]=p["gain"]/p["invested"]*100 if p["invested"] else None
        return dict(years=years,inflation=inflation*100,goal=goal,reached=reached,monthly=monthly,initial=initial,plans=plans,rows=rows,final=rows[-1],chart=chart_geometry(rows))

def chart_geometry(rows):
    # All monetary series share one zero-based axis, including year zero.
    maximum=max((r[k] for r in rows for k in ("nominal","real","invested")),default=D(0))
    scale=maximum or D(1)
    left,right,top,bottom=90,740,20,280
    years=max(1,len(rows)-1)
    def x(i): return left+(right-left)*i/years
    def y(v): return bottom-float(v/scale)*(bottom-top)
    series={k:" ".join(f"{x(i):.2f},{y(r[k]):.2f}" for i,r in enumerate(rows)) for k in ("nominal","real","invested")}
    ticks=[dict(y=y(scale*D(i)/4),value=maximum*D(i)/4) for i in range(5)]
    indices=sorted({0,years,*[round(years*i/5) for i in range(1,5)]})
    return dict(series=series,ticks=ticks,years=[dict(x=x(i),year=i) for i in indices])


def compare_scenarios(form):
    """Reuse the portfolio projection engine without touching saved plans."""
    common = {key: form.get(key, "") for key in ("years", "inflation", "initial_1", "monthly_1")}
    book = dict(id=1, name="Simulation", kind="OTHER")
    results = []
    for key in ("a", "b", "c"):
        simulation = project_plan([book], dict(common, rate_1=form.get("scenario_" + key, "")))
        results.append(dict(rate=simulation["plans"][0]["rate"], **simulation["final"]))
    return results
