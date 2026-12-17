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
        entries.append(dict(label=label,value=value,idx=i,pct=None,path=""))
    total=sum((x["value"] for x in entries),D(0)) if all(x["value"] is not None and x["value"]>=0 for x in entries) else None
    angle=-math.pi/2
    if total:
        for x in entries:
            x["pct"]=x["value"]/total*100
            sweep=float(x["value"]/total)*2*math.pi
            if sweep>=2*math.pi-1e-10:
                x["path"]="M 100 10 A 90 90 0 1 1 100 190 A 90 90 0 1 1 100 10 Z"
            elif sweep>0:
                sx,sy=100+90*math.cos(angle),100+90*math.sin(angle)
                ex,ey=100+90*math.cos(angle+sweep),100+90*math.sin(angle+sweep)
                x["path"]=f"M 100 100 L {sx:.6f} {sy:.6f} A 90 90 0 {int(sweep>math.pi)} 1 {ex:.6f} {ey:.6f} Z"
            angle+=sweep
    return dict(total=total,entries=entries)
