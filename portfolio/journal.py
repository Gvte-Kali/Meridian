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
    clauses=[]; params=[]
    state=filters.get("state","all")
    if state in ("pending","classified"):
        clauses.append("e.category "+("=" if state=="pending" else "!=")+" ?");params.append("À classer")
    for key,col in (("account","a.id"),("nature","e.category"),("expense","e.expense_category")):
        if filters.get(key):
            clauses.append(col+"=?");params.append(filters[key])
    for key,op in (("from",">="),("to","<=")):
        if filters.get(key):
            clauses.append("e.booked"+op+"?");params.append(day(filters[key]))
    q=filters.get("q","").strip()[:150]
    if q:
        clauses.append("instr(lower(e.label || ' ' || a.name || ' ' || e.amount || ' ' || e.booked),lower(?))>0");params.append(q)
    sort=filters.get("sort","date")
    order={"date":"e.booked","label":"e.label COLLATE NOCASE","account":"a.name COLLATE NOCASE","amount":"CAST(e.amount AS REAL)","nature":"e.category"}.get(sort,"e.booked")
    direction="ASC" if filters.get("dir")=="asc" else "DESC"
    clause="".join(" AND "+c for c in clauses)
    tracked=filters.get("history")!="1"
    rows=entries(db,owner,clause+" ORDER BY "+order+" "+direction+",e.id DESC LIMIT 51 OFFSET ?",(*params,50*index),tracked=tracked)
    items=[]
    for r in rows[:50]:
        declared=db.execute("SELECT id FROM declared_expense WHERE entry=?",(r["id"],)).fetchone()
        protected=bool(db.execute("SELECT 1 FROM paid WHERE entry=? UNION SELECT 1 FROM partial_payment WHERE entry=?",(r["id"],r["id"])).fetchone())
        items.append(dict(r,bulk=not protected and not declared and Decimal(r["amount"])<0 and r["category"] in ("À classer","Dépense variable"),linked=r["category"].startswith("Interne #"),declared=bool(declared),choices=[] if declared or r["category"].startswith("Interne #") else candidates(db,owner,r)))
    return dict(rows=items,more=len(rows)>50,index=index,categories=CATEGORIES,expense_categories=expense_categories(db,owner),filters=filters,query=urlencode({k:v for k,v in filters.items() if k not in ("offset","tab","view")}),pending=db.execute("SELECT count(*) FROM ("+QUERY+TRACKING+" AND e.category=?)",(owner,"À classer")).fetchone()[0])
