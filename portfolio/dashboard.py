"""Savings allocation: never count missing prices as zero."""
from decimal import Decimal as D
import math

def savings_summary(groups):
    kinds = ("LIVRET_A","PEA","CTO")
    labels = ("Livret A","PEA","CTO")
    entries=[]
    for i,(kind,label) in enumerate(zip(kinds,labels)):
        books=[g for g in groups if g["book"]["kind"]==kind]
        value=sum((g["value"] for g in books),D(0)) if all(g["value"] is not None for g in books) else None
        entries.append(dict(label=label,value=value,idx=i,pct=None,path="",estimated=any(g.get("estimated") for g in books)))
    return allocation(entries)


def allocation(entries):
    entries=[dict(x,pct=None,path="") for x in entries]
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
            angle+=sweep
    return dict(total=total,known=known,entries=entries,complete=complete)


def asset_summary(rows):
    entries=[]
    for i,p in enumerate(r for r in rows if r["quantity"]!=0):
        entries.append(dict(label=p["name"],value=p.get("value",p.get("cost")),estimated="value" not in p,idx=i%8))
    return allocation(entries)
