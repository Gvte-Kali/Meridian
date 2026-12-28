"""Savings allocation: never count missing prices as zero."""
from decimal import Decimal as D
import math

def savings_summary(groups):
    entries=[]
    for i,g in enumerate(g for g in groups if g["book"]["kind"]!="CURRENT"):
        book=g["book"]
        label=book["name"] if "name" in book.keys() else book["kind"]
        entries.append(dict(label=label,value=g["value"],idx=i%8,pct=None,path="",estimated=bool(g.get("estimated"))))
    return allocation(entries)


def allocation(entries):
    entries=[dict(x,pct=None,path="",slice_id=i,dx=0,dy=0) for i,x in enumerate(entries)]
    complete=all(x["value"] is not None and x["value"]>=0 for x in entries)
    known=sum((x["value"] for x in entries if x["value"] is not None and x["value"]>=0),D(0))
    total=known if complete else None
    angle=-math.pi/2
    if known:
        for x in entries:
            if x["value"] is None or x["value"]<0:
                continue
            x["pct"]=x["value"]/known*100
            sweep=float(x["value"]/known)*2*math.pi
            if sweep>=2*math.pi-1e-10:
                x["path"]="M 100 10 A 90 90 0 1 1 100 190 A 90 90 0 1 1 100 10 Z"
            elif sweep>0:
                sx,sy=100+90*math.cos(angle),100+90*math.sin(angle)
                ex,ey=100+90*math.cos(angle+sweep),100+90*math.sin(angle+sweep)
                x["path"]=f"M 100 100 L {sx:.6f} {sy:.6f} A 90 90 0 {int(sweep>math.pi)} 1 {ex:.6f} {ey:.6f} Z"
            if 0<sweep<2*math.pi-1e-10:
                x["dx"]=round(6*math.cos(angle+sweep/2),3)
                x["dy"]=round(6*math.sin(angle+sweep/2),3)
            angle+=sweep
    return dict(total=total,known=known,entries=entries,complete=complete)


def asset_summary(rows):
    entries=[]
    for i,p in enumerate(r for r in rows if r["quantity"]!=0):
        entries.append(dict(label=p["name"],value=p.get("value",p.get("cost")),estimated="value" not in p,idx=i%8,logo=p.get("logo",""),isin=p.get("isin",""),ticker=p.get("ticker","")))
    return allocation(entries)


def portfolio_summary(group):
    rows=group["rows"]
    opened=[p for p in rows if p["quantity"]!=0]
    def sum_field(items,key):
        if any(p.get(key) is None for p in items):
            return None
        return sum((p[key] for p in items),D(0))
    return dict(
        allocation=allocation([dict(label=group["book"]["name"],value=group["value"],estimated=group.get("estimated",False),idx=0)]) if group["cash"] else asset_summary(rows),
        invested=sum_field(opened,"cost") if not group["cash"] else None,
        gain=sum_field(opened,"gain") if not group["cash"] else None,
        realized=sum_field(rows,"realized") if not group["cash"] else None,
        fees=sum_field(rows,"fees") if not group["cash"] else None,
        active=sum(p["quantity"] is not None and p["quantity"]>0 for p in rows),
        closed=sum(p["quantity"]==0 for p in rows),
        unknown=sum(p["quantity"] is None for p in rows),
    )
