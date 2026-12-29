"""Conservative one-to-one matching of declared expenses to bank imports."""
from decimal import Decimal
from . import schedule
from datetime import date

def candidates(db,owner,expense):
    return [r for r in db.execute("""SELECT e.id,e.booked,e.amount,e.category,e.expense_category
        FROM bank_entry e JOIN bank_batch b ON b.id=e.batch JOIN manual_account a ON a.id=b.account
        WHERE a.owner=? AND a.id=? AND b.state='active' AND b.source!='Manuel'
        AND e.booked BETWEEN date(?,'-3 days') AND date(?,'+3 days')
        AND (a.tracking_start='' OR e.booked>=a.tracking_start)
        AND e.category IN ('À classer','Dépense variable')
        AND (? IS NULL OR e.expense_category IS NULL OR e.expense_category=?)
        AND NOT EXISTS(SELECT 1 FROM bank_envelope_assignment WHERE entry=e.id)
        AND NOT EXISTS(SELECT 1 FROM declared_expense WHERE entry=e.id)
        AND NOT EXISTS(SELECT 1 FROM paid WHERE entry=e.id)
        AND NOT EXISTS(SELECT 1 FROM partial_payment WHERE entry=e.id)
        ORDER BY e.booked,e.id""",(owner,expense["account"],expense["booked"],expense["booked"],expense["category"],expense["category"]))
        if Decimal(r["amount"])==-Decimal(expense["amount"])]

def pending(db,owner):
    return db.execute("""SELECT d.*,a.id account,x.category FROM declared_expense d
        JOIN manual_account a ON a.id=d.account
        LEFT JOIN expense_envelope x ON x.id=d.envelope
        WHERE a.owner=? AND d.entry IS NULL""",(owner,)).fetchall()

def link(db,expense,entry):
    db.execute("UPDATE declared_expense SET entry=? WHERE id=? AND entry IS NULL",(entry,expense["id"]))
    if expense["category"] is None:
        db.execute("UPDATE bank_entry SET category='Dépense variable' WHERE id=?",(entry,))
    else:
        db.execute("UPDATE bank_entry SET category='Dépense variable',expense_category=? WHERE id=?",(expense["category"],entry))

def auto(db,owner,batch):
    rows=pending(db,owner)
    options={d["id"]:candidates(db,owner,d) for d in rows}
    counts={}
    for matches in options.values():
        for e in matches:
            counts[e["id"]]=counts.get(e["id"],0)+1
    fresh={r[0] for r in db.execute("SELECT id FROM bank_entry WHERE batch=?",(batch,))}
    for d in rows:
        matches=options[d["id"]]
        if len(matches)==1 and counts[matches[0]["id"]]==1 and matches[0]["id"] in fresh:
            link(db,d,matches[0]["id"])

def handle(db,owner,form):
    if str(owner)!=form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    ident=form["expense"]
    if form["action"]=="expense_unmatch":
        row=db.execute("""SELECT d.entry FROM declared_expense d JOIN manual_account a ON a.id=d.account
            WHERE d.id=? AND a.owner=? AND d.entry IS NOT NULL""",(ident,owner)).fetchone()
        if not row:
            raise ValueError("Rapprochement indisponible.")
        db.execute("UPDATE bank_entry SET category='À classer',expense_category=NULL WHERE id=?",(row[0],))
        db.execute("UPDATE declared_expense SET entry=NULL WHERE id=?",(ident,))
        return
    expense=next((d for d in pending(db,owner) if str(d["id"])==ident),None)
    if not expense or not any(str(e["id"])==form["entry"] for e in candidates(db,owner,expense)):
        raise ValueError("Correspondance indisponible.")
    link(db,expense,int(form["entry"]))
