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
        id INTEGER PRIMARY KEY,
        account INTEGER NOT NULL REFERENCES manual_account(id),
        envelope INTEGER REFERENCES expense_envelope(id),
        booked TEXT NOT NULL, amount TEXT NOT NULL, label TEXT NOT NULL,
        entry INTEGER UNIQUE REFERENCES bank_entry(id),
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        after_mark INTEGER REFERENCES manual_mark(id) ON DELETE SET NULL,
        included_in_balance INTEGER NOT NULL DEFAULT 0)""")
    columns={r[1]:r for r in db.execute("PRAGMA table_info(declared_expense)")}
    if "account" not in columns or columns["envelope"][3]:
        # SQLite cannot change NOT NULL in place. Copy historic rows without losing bank links.
        db.execute("""CREATE TABLE declared_expense_upgrade(
            id INTEGER PRIMARY KEY,
            account INTEGER NOT NULL REFERENCES manual_account(id),
            envelope INTEGER REFERENCES expense_envelope(id),
            booked TEXT NOT NULL, amount TEXT NOT NULL, label TEXT NOT NULL,
            entry INTEGER UNIQUE REFERENCES bank_entry(id),
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            after_mark INTEGER REFERENCES manual_mark(id) ON DELETE SET NULL,
            included_in_balance INTEGER NOT NULL DEFAULT 0)""")
        mark="d.after_mark" if "after_mark" in columns else "NULL"
        included="d.included_in_balance" if "included_in_balance" in columns else "0"
        db.execute(f"""INSERT INTO declared_expense_upgrade
            (id,account,envelope,booked,amount,label,entry,created,after_mark,included_in_balance)
            SELECT d.id,x.account,d.envelope,d.booked,d.amount,d.label,d.entry,d.created,{mark},{included}
            FROM declared_expense d JOIN expense_envelope x ON x.id=d.envelope""")
        db.execute("DROP TABLE declared_expense")
        db.execute("ALTER TABLE declared_expense_upgrade RENAME TO declared_expense")
    else:
        if "after_mark" not in columns:
            db.execute("ALTER TABLE declared_expense ADD COLUMN after_mark INTEGER REFERENCES manual_mark(id) ON DELETE SET NULL")
        if "included_in_balance" not in columns:
            db.execute("ALTER TABLE declared_expense ADD COLUMN included_in_balance INTEGER NOT NULL DEFAULT 0")
    db.execute("CREATE INDEX IF NOT EXISTS expense_date ON declared_expense(envelope,booked)")
    db.execute("CREATE INDEX IF NOT EXISTS declared_account_date ON declared_expense(account,booked)")
    existing=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bank_envelope_assignment'").fetchone()
    db.execute("""CREATE TABLE IF NOT EXISTS bank_envelope_assignment(
        entry INTEGER PRIMARY KEY REFERENCES bank_entry(id) ON DELETE CASCADE,
        envelope INTEGER NOT NULL REFERENCES expense_envelope(id))""")
    if not existing:
        # Preserve bank expenses that were already counted by the old category-based method.
        # Only perform the conversion once; future category classification must not assign budgets.
        db.execute("""INSERT OR IGNORE INTO bank_envelope_assignment(entry,envelope)
            SELECT e.id,x.id FROM bank_entry e
            JOIN bank_batch b ON b.id=e.batch JOIN manual_account a ON a.id=b.account
            JOIN expense_envelope x ON x.account=a.id AND x.owner=a.owner
            WHERE b.state='active' AND e.expense_category=x.category
            AND e.category NOT LIKE 'Interne #%'
            AND CAST(e.amount AS REAL)<0
            AND e.booked>=x.starts AND (x.ends IS NULL OR e.booked<=x.ends)
            AND NOT EXISTS(SELECT 1 FROM declared_expense d WHERE d.entry=e.id)
            AND NOT EXISTS(SELECT 1 FROM paid p WHERE p.entry=e.id)
            AND NOT EXISTS(SELECT 1 FROM partial_payment p WHERE p.entry=e.id)""")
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
    rows=db.execute("""SELECT d.*,COALESCE(c.name,'Sans enveloppe') category_name,
        COALESCE(c.archived,0) category_archived,a.name account_name,a.currency
        FROM declared_expense d
        JOIN manual_account a ON a.id=d.account
        LEFT JOIN expense_envelope x ON x.id=d.envelope
        LEFT JOIN expense_category c ON c.id=x.category
        WHERE a.owner=? AND d.booked>=? AND d.booked<?
        ORDER BY d.booked DESC,d.id DESC""",
        (owner,start.isoformat(),end.isoformat())).fetchall()
    pending={d["id"]:d for d in expense_matching.pending(db,owner)}
    return [dict(r,choices=expense_matching.candidates(db,owner,pending[r["id"]]) if r["id"] in pending else []) for r in rows]


def active_envelope(db,owner,ident,account,booked):
    if not ident:
        return None
    period=schedule.cycle_month(date.fromisoformat(booked),schedule.cycle_settings(db,owner))
    match=next((x for x in view(db,owner,period)["rows"] if str(x["id"])==str(ident)),None)
    if not match or str(match["account"])!=str(account) or match["account_archived"] or match["category_archived"]:
        raise ValueError("Enveloppe indisponible pour ce compte et cette date.")
    if booked<match["starts"] or match["ends"] and booked>match["ends"]:
        raise ValueError("Enveloppe inactive à cette date.")
    return match


def declare(db,owner,form):
    if str(owner)!=form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    ident=form.get("expense")
    row=None
    if ident:
        row=db.execute("""SELECT d.* FROM declared_expense d
            JOIN manual_account a ON a.id=d.account
            WHERE d.id=? AND a.owner=? AND d.entry IS NULL""",(ident,owner)).fetchone()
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
    account=form.get("account") or (row["account"] if row else None)
    if not db.execute("""SELECT 1 FROM manual_account WHERE id=? AND owner=?
        AND archived=0 AND kind IN ('Courant','Joint')""",(account,owner)).fetchone():
        raise ValueError("Compte de dépense indisponible.")
    envelope=form.get("envelope") or None
    if envelope:
        active_envelope(db,owner,envelope,account,booked.isoformat())
    included=int(form.get("included_in_balance")=="yes") if "balance_mode" in form else (row["included_in_balance"] if row else 0)
    mark=None
    if not included and (form.get("after_mark")=="yes" or "balance_mode" in form):
        latest=db.execute("SELECT id,valued FROM manual_mark WHERE account=? ORDER BY valued DESC,id DESC LIMIT 1",
                          (account,)).fetchone()
        if not latest:
            raise ValueError("Solde de référence introuvable.")
        if latest["valued"]==booked.isoformat():
            mark=latest["id"]
        elif form.get("after_mark")=="yes":
            raise ValueError("Cette option nécessite la date du dernier solde.")
        elif booked.isoformat()<latest["valued"]:
            raise ValueError("Cette dépense précède le dernier solde : cochez l’option déjà incluse.")
    values=(account,envelope,booked.isoformat(),str(amount),label,mark,included)
    if ident:
        db.execute("""UPDATE declared_expense
            SET account=?,envelope=?,booked=?,amount=?,label=?,after_mark=?,included_in_balance=?
            WHERE id=?""",(*values,ident))
    else:
        db.execute("""INSERT INTO declared_expense
            (account,envelope,booked,amount,label,after_mark,included_in_balance)
            VALUES(?,?,?,?,?,?,?)""",values)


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
        amounts=db.execute("""SELECT e.amount FROM bank_entry e JOIN bank_envelope_assignment be ON be.entry=e.id JOIN bank_batch b ON b.id=e.batch
            JOIN manual_account a ON a.id=b.account WHERE a.owner=? AND a.id=? AND b.state='active'
            AND be.envelope=? AND e.booked>=? AND e.booked<? AND (a.tracking_start='' OR e.booked>=a.tracking_start)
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

