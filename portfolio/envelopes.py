"""Cycle-based expense envelopes; no artificial dated payments."""
from datetime import date
from decimal import Decimal
from . import schedule, budget
from .bank_csv import money

def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS expense_envelope(
        id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES profile(id),
        account INTEGER NOT NULL REFERENCES manual_account(id),
        category INTEGER NOT NULL REFERENCES expense_category(id),
        starts TEXT NOT NULL, ends TEXT, UNIQUE(owner,account,category))""")
    db.execute("""CREATE TABLE IF NOT EXISTS declared_expense(
        id INTEGER PRIMARY KEY, envelope INTEGER NOT NULL REFERENCES expense_envelope(id),
        booked TEXT NOT NULL, amount TEXT NOT NULL, label TEXT NOT NULL,
        entry INTEGER UNIQUE REFERENCES bank_entry(id), created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    if "after_mark" not in {r[1] for r in db.execute("PRAGMA table_info(declared_expense)")}:
        db.execute("ALTER TABLE declared_expense ADD COLUMN after_mark INTEGER REFERENCES manual_mark(id) ON DELETE SET NULL")
    if "included_in_balance" not in {r[1] for r in db.execute("PRAGMA table_info(declared_expense)")}:
        db.execute("ALTER TABLE declared_expense ADD COLUMN included_in_balance INTEGER NOT NULL DEFAULT 0")
    db.execute("CREATE INDEX IF NOT EXISTS expense_date ON declared_expense(envelope,booked)")
    for table in ("envelope_version","envelope_override"):
        db.execute(f"""CREATE TABLE IF NOT EXISTS {table}(
            envelope INTEGER NOT NULL REFERENCES expense_envelope(id),
            period TEXT NOT NULL, amount TEXT NOT NULL, reserve INTEGER NOT NULL,
            PRIMARY KEY(envelope,period))""")

def handle(db,owner,form):
    if str(owner)!=form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    settings=schedule.cycle_settings(db,owner)
    current=schedule.cycle_month(date.today(),settings)
    period=budget.period(form["period"])
    if period<current:
        raise ValueError("Les cycles passés sont conservés.")
    amount=money(form["amount"])
    if amount<0:
        raise ValueError("Budget positif ou nul attendu.")
    reserve=int(form.get("reserve")=="yes")
    if form["action"]=="envelope_new":
        account,category=form["account"],form["category"]
        if not db.execute("SELECT 1 FROM manual_account WHERE id=? AND owner=? AND archived=0 AND kind IN ('Courant','Joint')",(account,owner)).fetchone():
            raise ValueError("Compte indisponible.")
        if not db.execute("SELECT 1 FROM expense_category WHERE id=? AND owner=? AND archived=0",(category,owner)).fetchone():
            raise ValueError("Catégorie indisponible.")
        starts=date.fromisoformat(form["starts"])
        ends=date.fromisoformat(form["ends"]) if form.get("ends") else None
        if schedule.cycle_month(starts,settings)<current or (ends and ends<starts):
            raise ValueError("Dates invalides.")
        if db.execute("SELECT 1 FROM expense_envelope WHERE owner=? AND account=? AND category=?",(owner,account,category)).fetchone():
            raise ValueError("Une enveloppe existe déjà pour ce compte et cette catégorie.")
        ident=db.execute("INSERT INTO expense_envelope(owner,account,category,starts,ends) VALUES(?,?,?,?,?)",(owner,account,category,starts.isoformat(),ends.isoformat() if ends else None)).lastrowid
        period=schedule.cycle_month(starts,settings)
        table="envelope_version"
    else:
        ident=form["envelope"]
        if not db.execute("SELECT 1 FROM expense_envelope WHERE id=? AND owner=?",(ident,owner)).fetchone():
            raise ValueError("Enveloppe indisponible.")
        table="envelope_override" if form.get("edit_scope")=="once" else "envelope_version"
    db.execute(f"INSERT INTO {table} VALUES(?,?,?,?) ON CONFLICT(envelope,period) DO UPDATE SET amount=excluded.amount,reserve=excluded.reserve",(ident,period,str(amount),reserve))

def declarations(db,owner,period):
    start,end=schedule.cycle_bounds(period,schedule.cycle_settings(db,owner))
    from . import expense_matching
    rows=db.execute("""SELECT d.*,c.name category_name,c.archived category_archived,a.name account_name,a.currency
        FROM declared_expense d JOIN expense_envelope x ON x.id=d.envelope
        JOIN expense_category c ON c.id=x.category JOIN manual_account a ON a.id=x.account
        WHERE x.owner=? AND d.booked>=? AND d.booked<? ORDER BY d.booked DESC,d.id DESC""",
        (owner,start.isoformat(),end.isoformat())).fetchall()
    pending={d["id"]:d for d in expense_matching.pending(db,owner)}
    return [dict(r,choices=expense_matching.candidates(db,owner,pending[r["id"]]) if r["id"] in pending else []) for r in rows]

def declare(db,owner,form):
    if str(owner)!=form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    ident=form.get("expense")
    if ident:
        row=db.execute("""SELECT d.* FROM declared_expense d JOIN expense_envelope x ON x.id=d.envelope
            WHERE d.id=? AND x.owner=? AND d.entry IS NULL""",(ident,owner)).fetchone()
        if not row:
            raise ValueError("Dépense indisponible ou déjà rapprochée.")
        if form["action"]=="expense_delete":
            db.execute("DELETE FROM declared_expense WHERE id=?",(ident,))
            return
    elif form["action"]!="expense_new":
        raise ValueError("Dépense inconnue.")
    booked=date.fromisoformat(form["booked"])
    amount=money(form["amount"])
    label=form.get("label","").strip()
    if booked>date.today() or amount<=0 or len(label)>150:
        raise ValueError("Date, montant ou libellé invalide.")
    period=schedule.cycle_month(booked,schedule.cycle_settings(db,owner))
    env=next((r for r in view(db,owner,period)["rows"] if str(r["id"])==form["envelope"]),None)
    if not env or env["account_archived"] or booked.isoformat()<env["starts"] or (env["ends"] and booked.isoformat()>env["ends"]):
        raise ValueError("Enveloppe indisponible à cette date.")
    if not db.execute("SELECT 1 FROM expense_category WHERE id=? AND archived=0",(env["category"],)).fetchone():
        raise ValueError("Catégorie archivée.")
    included=int(form.get("included_in_balance")=="yes") if "balance_mode" in form else (row["included_in_balance"] if ident else 0)
    mark=None
    if not included and (form.get("after_mark")=="yes" or "balance_mode" in form):
        latest=db.execute("SELECT id,valued FROM manual_mark WHERE account=? ORDER BY valued DESC,id DESC LIMIT 1",
                          (env["account"],)).fetchone()
        if latest["valued"]==booked.isoformat():
            mark=latest["id"]
        elif form.get("after_mark")=="yes":
            raise ValueError("Cette option nécessite la date du dernier solde.")
        elif booked.isoformat()<latest["valued"]:
            raise ValueError("Cette dépense précède le dernier solde : cochez l’option déjà incluse.")
    values=(env["id"],booked.isoformat(),str(amount),label,mark,included)
    if ident:
        db.execute("UPDATE declared_expense SET envelope=?,booked=?,amount=?,label=?,after_mark=?,included_in_balance=? WHERE id=?",(*values,ident))
    else:
        db.execute("INSERT INTO declared_expense(envelope,booked,amount,label,after_mark,included_in_balance) VALUES(?,?,?,?,?,?)",values)

def view(db,owner,period):
    settings=schedule.cycle_settings(db,owner)
    start,end=schedule.cycle_bounds(period,settings)
    rows=[]
    for r in db.execute("""SELECT x.*,a.name account_name,a.currency,a.archived account_archived,c.name category_name,c.archived category_archived,
        COALESCE(o.amount,v.amount) amount,COALESCE(o.reserve,v.reserve) reserve
        FROM expense_envelope x JOIN manual_account a ON a.id=x.account
        JOIN expense_category c ON c.id=x.category JOIN envelope_version v ON v.envelope=x.id
        LEFT JOIN envelope_override o ON o.envelope=x.id AND o.period=?
        WHERE x.owner=? AND v.period=(SELECT max(period) FROM envelope_version WHERE envelope=x.id AND period<=?)
        AND x.starts<? AND (x.ends IS NULL OR x.ends>=?) ORDER BY a.name,c.name""",(period,owner,period,end.isoformat(),start.isoformat())):
        lo=max(start.isoformat(),r["starts"])
        amounts=db.execute("""SELECT e.amount FROM bank_entry e JOIN bank_batch b ON b.id=e.batch
            JOIN manual_account a ON a.id=b.account WHERE a.owner=? AND a.id=? AND b.state='active'
            AND e.expense_category=? AND e.booked>=? AND e.booked<? AND (a.tracking_start='' OR e.booked>=a.tracking_start)
            AND (? IS NULL OR e.booked<=?) AND e.category IN ('Dépense fixe','Dépense variable','Prélèvement','Frais')
            AND NOT EXISTS(SELECT 1 FROM declared_expense WHERE entry=e.id)
            AND NOT EXISTS(SELECT 1 FROM paid WHERE entry=e.id)
            AND NOT EXISTS(SELECT 1 FROM partial_payment WHERE entry=e.id)""",(owner,r["account"],r["category"],lo,end.isoformat(),r["ends"],r["ends"]))
        spent=sum((-Decimal(a[0]) for a in amounts if Decimal(a[0])<0),Decimal(0))
        pending=sum((Decimal(d[0]) for d in db.execute("""SELECT amount FROM declared_expense
            WHERE envelope=? AND booked>=? AND booked<? AND entry IS NULL AND (? IS NULL OR booked<=?)""",
            (r["id"],lo,end.isoformat(),r["ends"],r["ends"]))),Decimal(0))
        confirmed=sum((Decimal(d[0]) for d in db.execute("""SELECT amount FROM declared_expense WHERE envelope=? AND booked>=? AND booked<? AND entry IS NOT NULL AND (? IS NULL OR booked<=?)""",(r["id"],lo,end.isoformat(),r["ends"],r["ends"]))),Decimal(0))
        refunds=Decimal(0)
        month=start.isoformat()[:7]
        while month<= (end-schedule.timedelta(days=1)).isoformat()[:7]:
            for transfer in schedule.occurrences(db,owner,month):
                if transfer["refund_envelope"]!=r["id"] or not transfer["enabled"]:
                    continue
                when=schedule.due(month,transfer["due"]).isoformat()
                if lo<=when<end.isoformat() and transfer["starts"]<=when and (not transfer["ends"] or when<=transfer["ends"]) and (not r["ends"] or when<=r["ends"]):
                    refunds+=Decimal(transfer["amount"])
            month=schedule.shift_month(month,1)
        bank_spent=spent+confirmed
        spent+=refunds
        spent+=pending+confirmed
        amount=Decimal(r["amount"])
        rows.append(dict(r,amount=amount,spent=spent,pending=pending,bank_spent=bank_spent,remaining=amount-spent,provision=max(Decimal(0),amount-spent) if r["reserve"] and not r["account_archived"] else Decimal(0)))
    totals={}
    today=date.today()
    days=max(0,(end-max(today,start)).days)
    for r in rows:
        t=totals.setdefault(r["currency"],dict(amount=Decimal(0),spent=Decimal(0),pending=Decimal(0),bank_spent=Decimal(0),remaining=Decimal(0),provision=Decimal(0),overspend=Decimal(0)))
        for key in ("amount","spent","pending","bank_spent","remaining","provision"):
            t[key]+=r[key]
        t["overspend"]+=max(Decimal(0),-r["remaining"])
        r["percent"]=int(r["spent"]*100/r["amount"]) if r["amount"] else (100 if r["spent"] else 0)
        r["status"]="over" if r["remaining"]<0 else "full" if r["percent"]>=100 else "warning" if r["percent"]>=80 else "ok"
        r["daily"]=max(Decimal(0),r["remaining"])/days if days else None
    for t in totals.values():
        t["daily"]=max(Decimal(0),t["remaining"])/days if days else None
    return dict(rows=rows,totals=totals,days=days,period=period,start=start.isoformat(),end=end.isoformat(),current=schedule.cycle_month(today,settings))

def comparison(db,owner,period):
    return [view(db,owner,schedule.shift_month(period,-i)) for i in range(5,-1,-1)]

