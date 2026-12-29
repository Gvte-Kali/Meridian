"""Profile-scoped journal with explicit transfer matching."""

from decimal import Decimal
from datetime import date
import secrets
from .bank_csv import money, day

CATEGORIES = (
    "À classer",
    "Revenu",
    "Contribution",
    "Dépense fixe",
    "Dépense variable",
    "Prélèvement",
    "Frais",
    "Remboursement",
    "Dividende",
    "Intérêts",
    "Virement",
    "Achat de titres",
    "Vente de titres",
    "Plan",
    "Saveback",
    "Round-up",
)

QUERY = """SELECT e.id,e.label,e.booked,e.amount,e.category,e.expense_category,e.batch,a.id account,a.name,a.currency
 FROM bank_entry e JOIN bank_batch b ON e.batch=b.id JOIN manual_account a ON a.id=b.account
 WHERE b.state='active' AND a.owner=?"""


TRACKING = " AND (a.tracking_start='' OR e.booked>=a.tracking_start)"


def entries(db, owner, clause="", params=(), tracked=False):
    return db.execute(QUERY + (TRACKING if tracked else "") + clause, (owner, *params)).fetchall()


def expense_categories(db, owner):
    return db.execute("SELECT * FROM expense_category WHERE owner=? ORDER BY archived,name",(owner,)).fetchall()


def category_handle(db, owner, form):
    if str(owner)!=form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    ident=form.get("category_id")
    action=form["action"]
    if action=="expense_category_toggle":
        if not db.execute("UPDATE expense_category SET archived=1-archived WHERE id=? AND owner=?",(ident,owner)).rowcount:
            raise ValueError("Catégorie indisponible.")
        return
    name=" ".join(form.get("name","").split())
    if not name or len(name)>80:
        raise ValueError("Nom de catégorie invalide.")
    if db.execute("SELECT 1 FROM expense_category WHERE owner=? AND name=? AND id!=?",(owner,name,ident or 0)).fetchone():
        raise ValueError("Cette catégorie existe déjà.")
    if ident:
        if not db.execute("UPDATE expense_category SET name=? WHERE id=? AND owner=?",(name,ident,owner)).rowcount:
            raise ValueError("Catégorie indisponible.")
    else:
        db.execute("INSERT INTO expense_category(owner,name) VALUES(?,?)",(owner,name))


def manual(db, owner, actor, form):
    account = db.execute(
        """SELECT id FROM manual_account WHERE id=? AND owner=?
        AND archived=0 AND kind NOT IN ('Dette','Crédit','Dette personnelle')""",
        (form["account"], owner),
    ).fetchone()
    amount = money(form["amount"])
    booked = day(form["booked"])
    if not account or not amount or date.fromisoformat(booked) > date.today():
        raise ValueError("Compte, date ou montant invalide.")
    batch = db.execute(
        """INSERT INTO bank_batch(account,actor,source,state,added,skipped)
        VALUES(?,?,'Manuel','active',1,0)""",
        (account[0], actor),
    ).lastrowid
    db.execute(
        """INSERT INTO bank_entry(batch,uid,fingerprint,booked,amount)
        VALUES(?,?,?, ?,?)""",
        (batch, secrets.token_hex(16), "manual", booked, format(amount, ".2f")),
    )


def candidates(db, owner, row):
    return entries(
        db,
        owner,
        """ AND a.id!=? AND a.currency=? AND e.amount=?
        AND e.booked BETWEEN date(?, '-3 days') AND date(?, '+3 days')
        AND e.category NOT LIKE 'Interne #%'
        AND NOT EXISTS(SELECT 1 FROM declared_expense WHERE entry=e.id)
        ORDER BY e.booked,e.id""",
        (
            row["account"],
            row["currency"],
            format(-Decimal(row["amount"]), ".2f"),
            row["booked"],
            row["booked"],
        ),
        tracked=True,
    )


def handle(db, owner, actor, form):
    if str(owner) != form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    if form["action"] == "entry_bulk":
        ids=form.getlist("entries") if hasattr(form,"getlist") else []
        if not ids or len(ids)>100:
            raise ValueError("Sélection invalide.")
        category=form.get("expense_category")
        if not db.execute("SELECT 1 FROM expense_category WHERE id=? AND owner=? AND archived=0",(category,owner)).fetchone():
            raise ValueError("Catégorie indisponible.")
        validated=[]
        for ident in set(ids):
            rows=entries(db,owner," AND e.id=?",(ident,),tracked=True)
            if not rows or Decimal(rows[0]["amount"])>=0 or rows[0]["category"] not in ("À classer","Dépense variable") or db.execute("SELECT 1 FROM declared_expense WHERE entry=? UNION SELECT 1 FROM paid WHERE entry=? UNION SELECT 1 FROM partial_payment WHERE entry=?",(ident,ident,ident)).fetchone():
                raise ValueError("Sélection contenant une opération non éligible.")
            validated.append(ident)
        for ident in validated:
            db.execute("UPDATE bank_entry SET category='Dépense variable',expense_category=? WHERE id=?",(category,ident))
        return
    if form["action"] == "entry_manual":
        return manual(db, owner, actor, form)
    found = entries(db, owner, " AND e.id=?", (form["entry"],))
    if not found:
        raise ValueError("Opération indisponible.")
    row = found[0]
    if form["action"] == "entry_envelope":
        if Decimal(row["amount"])>=0 or row["category"].startswith("Interne #"):
            raise ValueError("Seule une dépense bancaire peut être associée à une enveloppe.")
        if db.execute("SELECT 1 FROM paid WHERE entry=? UNION SELECT 1 FROM partial_payment WHERE entry=?",
                      (row["id"],row["id"])).fetchone():
            raise ValueError("Opération liée à une échéance : dissociez son rapprochement d'abord.")
        from . import envelopes
        selected=form.get("envelope") or None
        if selected:
            selected=envelopes.active_envelope(db,owner,selected,row["account"],row["booked"])["id"]
        declared=db.execute("SELECT id FROM declared_expense WHERE entry=?",(row["id"],)).fetchone()
        if declared:
            # One economic expense: update the linked declaration, not a second bank allocation.
            db.execute("UPDATE declared_expense SET envelope=? WHERE id=?",(selected,declared["id"]))
            db.execute("DELETE FROM bank_envelope_assignment WHERE entry=?",(row["id"],))
        elif selected is None:
            db.execute("DELETE FROM bank_envelope_assignment WHERE entry=?",(row["id"],))
        else:
            db.execute("""INSERT INTO bank_envelope_assignment(entry,envelope) VALUES(?,?)
                ON CONFLICT(entry) DO UPDATE SET envelope=excluded.envelope""",(row["id"],selected))
        return
    if db.execute("SELECT 1 FROM declared_expense WHERE entry=?",(row["id"],)).fetchone():
        raise ValueError("Dissociez la dépense déclarée avant modification.")
    if row["category"] != form["previous"]:
        raise ValueError("Catégorie modifiée. Rechargez la page.")
    if row["category"].startswith("Interne #"):
        if form["action"] != "entry_unlink":
            raise ValueError("Dissociez le virement avant modification.")
        db.execute(
            "UPDATE bank_entry SET category='À classer' WHERE id IN (?,?)",
            (row["id"], int(row["category"].split("#")[1])),
        )
        return
    category = form["category"]
    if form.get("partner"):
        partner = next(
            (p for p in candidates(db, owner, row) if str(p["id"]) == form["partner"]),
            None,
        )
        if not partner:
            raise ValueError("Rapprochement indisponible.")
        category = f"Interne #{partner['id']}"
        db.execute(
            "UPDATE bank_entry SET category=?,expense_category=NULL WHERE id=?",
            (f"Interne #{row['id']}", partner["id"]),
        )
        db.execute("DELETE FROM bank_envelope_assignment WHERE entry IN (?,?)",(row["id"],partner["id"]))
    elif category not in CATEGORIES:
        raise ValueError("Catégorie invalide.")
    expense = form.get("expense_category") or None
    if category not in ("Dépense fixe","Dépense variable","Prélèvement","Frais") or Decimal(row["amount"])>=0:
        expense=None
    if expense and not db.execute("SELECT 1 FROM expense_category WHERE id=? AND owner=? AND (archived=0 OR id=?)",(expense,owner,row["expense_category"])).fetchone():
        raise ValueError("Catégorie de dépenses indisponible.")
    if form.get("remember_merchant")=="yes":
        if category!="Dépense variable" or not expense:
            raise ValueError("La mémorisation nécessite une catégorie de dépense variable.")
        from . import merchant_rules
        merchant_rules.remember(db,owner,row["label"],expense)
    db.execute("UPDATE bank_entry SET category=?,expense_category=? WHERE id=?", (category,expense,row["id"]))


def page(db,owner,index,classified=False,filters=None):
    from urllib.parse import urlencode
    filters=filters or {}
    index=int(index) if index.isascii() and index.isdigit() and len(index)<=6 else 0
    tracked=filters.get("history")!="1"
    db.create_function("fold",1,str.casefold,deterministic=True)
    def compare_amount(a,b):
        x,y=Decimal(a),Decimal(b)
        return (x>y)-(x<y)
    db.create_collation("money_order",compare_amount)
    sql = "WITH journal AS (SELECT bank.*, 'bank' source, NULL envelope FROM ("+QUERY+(TRACKING if tracked else "")+""") bank
        UNION ALL SELECT d.id,d.label,d.booked,'-'||d.amount,
        'Dépense variable',x.category,NULL,a.id,a.name,a.currency,'declared',d.envelope
        FROM declared_expense d JOIN manual_account a ON a.id=d.account
        LEFT JOIN expense_envelope x ON x.id=d.envelope
        WHERE a.owner=? AND d.entry IS NULL
        AND (?=0 OR a.tracking_start='' OR d.booked>=a.tracking_start))
        SELECT * FROM journal WHERE 1"""
    args=[owner,owner,int(tracked)]
    sql+=dict(pending=" AND category='À classer'",classified=" AND category!='À classer' AND source='bank'",
              declared=" AND source='declared'").get(filters.get("state"),"")
    for key,col in (("account","account"),("nature","category"),("expense","expense_category"),("source","source")):
        if filters.get(key):
            sql+=f" AND {col}=?"
            args.append(filters[key])
    for key,op in (("from",">="),("to","<=")):
        if filters.get(key):
            sql+=f" AND booked{op}?"
            args.append(day(filters[key]))
    q=filters.get("q","").strip().casefold()[:150]
    if q:
        sql+=" AND instr(fold(label||' '||name||' '||amount||' '||booked),?)>0"
        args.append(q)
    key={"label":"fold(label)","account":"fold(name)","amount":"amount COLLATE money_order",
         "nature":"fold(category)"}.get(filters.get("sort"),"booked")
    direction=" ASC" if filters.get("dir")=="asc" else " DESC"
    order=", ".join(k+direction for k in (key,"source","id"))
    total=db.execute("SELECT count(*) FROM ("+sql+")",args).fetchone()[0]
    items=[]
    for r in db.execute(sql+" ORDER BY "+order+" LIMIT 50 OFFSET ?",(*args,index*50)):
        if r["source"]=="declared":
            assoc=db.execute("""SELECT x.id,c.name FROM declared_expense d
                LEFT JOIN expense_envelope x ON x.id=d.envelope
                LEFT JOIN expense_category c ON c.id=x.category WHERE d.id=?""",(r["id"],)).fetchone()
            items.append(dict(r,bulk=False,linked=False,declared=True,assignable=False,choices=[],
                              envelope=assoc["id"] if assoc else None,
                              envelope_name=assoc["name"] if assoc else None))
            continue
        declared=db.execute("SELECT id,envelope FROM declared_expense WHERE entry=?",(r["id"],)).fetchone()
        allocated=db.execute("SELECT envelope FROM bank_envelope_assignment WHERE entry=?",(r["id"],)).fetchone()
        association=declared["envelope"] if declared else allocated["envelope"] if allocated else None
        label=db.execute("""SELECT c.name FROM expense_envelope x JOIN expense_category c ON c.id=x.category
            WHERE x.id=?""",(association,)).fetchone() if association else None
        protected=bool(db.execute("SELECT 1 FROM paid WHERE entry=? UNION SELECT 1 FROM partial_payment WHERE entry=?",(r["id"],r["id"])).fetchone())
        internal=r["category"].startswith("Interne #")
        items.append(dict(r,bulk=tracked and not protected and not declared and Decimal(r["amount"])<0 and r["category"] in ("À classer","Dépense variable"),
                          linked=internal,declared=bool(declared),assignable=not protected and not internal and Decimal(r["amount"])<0,
                          envelope=association,envelope_name=label[0] if label else None,
                          choices=[] if declared or internal else candidates(db,owner,r)))
    envelope_choices=db.execute("""SELECT x.id,x.account,x.starts,x.ends,c.name category_name,
        c.archived category_archived,a.archived account_archived
        FROM expense_envelope x JOIN expense_category c ON c.id=x.category
        JOIN manual_account a ON a.id=x.account
        WHERE x.owner=? ORDER BY a.name,c.name""",(owner,)).fetchall()
    return dict(rows=items,total=total,more=total>(index+1)*50,index=index,categories=CATEGORIES,
                expense_categories=expense_categories(db,owner),envelopes=envelope_choices,
                filters=filters,query=urlencode({k:v for k,v in filters.items() if k not in ("offset","tab","view")}),
                pending=db.execute("SELECT count(*) FROM ("+QUERY+TRACKING+" AND e.category=?)",(owner,"À classer")).fetchone()[0])
