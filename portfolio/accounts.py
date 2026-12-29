"""Supplementary balances. No implicit FX or link to a securities book."""
import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

KINDS = ("Courant", "Joint", "Livret A", "Livret Bleu", "Autre livret",
         "Assurance-vie", "Actif manuel", "Crédit", "Dette personnelle", "Créance personnelle")
LIABILITIES = ("Dette", "Crédit", "Dette personnelle")
NON_CASH = LIABILITIES + ("Créance personnelle",)


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS manual_account(
        id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES profile(id),
        name TEXT NOT NULL, bank TEXT NOT NULL, kind TEXT NOT NULL, currency TEXT NOT NULL,
        note TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0,
        UNIQUE(owner,bank,name))""")
    if "tracking_start" not in {r[1] for r in db.execute("PRAGMA table_info(manual_account)")}:
        db.execute("ALTER TABLE manual_account ADD COLUMN tracking_start TEXT NOT NULL DEFAULT ''")
    if "payment_default" not in {r[1] for r in db.execute("PRAGMA table_info(manual_account)")}:
        db.execute("ALTER TABLE manual_account ADD COLUMN payment_default INTEGER NOT NULL DEFAULT 0")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_payment_default ON manual_account(owner) WHERE payment_default=1")
    db.execute("""CREATE TABLE IF NOT EXISTS manual_mark(
        id INTEGER PRIMARY KEY, account INTEGER NOT NULL REFERENCES manual_account(id),
        valued TEXT NOT NULL, balance TEXT NOT NULL, share TEXT NOT NULL, rate TEXT,
        recorded TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    if "credit_schedule" not in {r[1] for r in db.execute("PRAGMA table_info(manual_account)")}:
        db.execute("ALTER TABLE manual_account ADD COLUMN credit_schedule INTEGER")
    db.execute("""CREATE TABLE IF NOT EXISTS debt_repayment(
        id INTEGER PRIMARY KEY, debt INTEGER NOT NULL REFERENCES manual_account(id),
        account INTEGER NOT NULL REFERENCES manual_account(id), booked TEXT NOT NULL,
        amount TEXT NOT NULL, entry INTEGER UNIQUE REFERENCES bank_entry(id),
        note TEXT NOT NULL DEFAULT '')""")
    for column,definition in (("included","INTEGER NOT NULL DEFAULT 1"),("reference_mark","INTEGER")):
        if column not in {r[1] for r in db.execute("PRAGMA table_info(debt_repayment)")}:
            db.execute(f"ALTER TABLE debt_repayment ADD COLUMN {column} {definition}")
    db.execute("CREATE INDEX IF NOT EXISTS mark_date ON manual_mark(account,valued DESC,id DESC)")


def number(value):
    value = value.strip().replace(",", ".")
    if not re.fullmatch(r"-?[0-9]{1,15}(?:\.[0-9]{1,6})?", value):
        raise ValueError("Nombre attendu avec six décimales au maximum.")
    return Decimal(value)


def save(db, owner, form):
    if form.get("action")=="debt_repay":
        return repay(db,owner,form)
    ident = form.get("account")
    creating = not ident
    if ident:
        row = db.execute("SELECT * FROM manual_account WHERE id=? AND owner=? AND archived=0",
                         (ident, owner)).fetchone()
        if not row:
            raise ValueError("Compte indisponible.")
        if form.get("action") == "account_payment_default":
            if row["kind"] not in ("Courant", "Joint"):
                raise ValueError("Sélectionnez un compte courant ou joint.")
            db.execute("UPDATE manual_account SET payment_default=0 WHERE owner=?", (owner,))
            db.execute("UPDATE manual_account SET payment_default=1 WHERE id=? AND owner=?", (ident,owner))
            return
        if form.get("action") == "account_tracking":
            value = form.get("tracking_start", "").strip()
            if value:
                value = date.fromisoformat(value).isoformat()
            db.execute("UPDATE manual_account SET tracking_start=? WHERE id=? AND owner=?", (value,ident,owner))
            return
        if form.get("action") == "account_archive":
            db.execute("UPDATE manual_account SET archived=1, payment_default=0 WHERE id=?", (ident,))
            return
        kind, currency = row["kind"], row["currency"]
        if kind in LIABILITIES and form.get("kind") in LIABILITIES:
            kind = form["kind"]
    else:
        kind, currency = form["kind"], form["currency"].strip().upper()
    name, bank, note = (form.get(k,"").strip() for k in ("name","bank","note"))
    if not name or max(len(name),len(bank)) > 100 or len(note)>500:
        raise ValueError("Vérifiez le nom, l’établissement et le commentaire.")
    if kind not in KINDS + ("Dette",) or not re.fullmatch("[A-Z]{3}", currency):
        raise ValueError("Type ou devise invalide.")
    balance, share = number(form["balance"]), number(form["share"])
    rate = str(number(form["rate"])) if form.get("rate") else None
    if not 0 < share <= 100 or (kind in NON_CASH and balance<0):
        raise ValueError("Part entre 0 exclu et 100 %. Saisissez une dette en positif.")
    try:
        valued = date.fromisoformat(form["valued"])
        if valued > date.today():
            raise ValueError
    except ValueError:
        raise ValueError("Date de solde invalide ou future.") from None
    if ident:
        db.execute("UPDATE manual_account SET name=?, bank=?, note=?, kind=? WHERE id=?",
                   (name,bank,note,kind,ident))
    else:
        ident = db.execute("""INSERT INTO manual_account(owner,name,bank,kind,currency,note)
                            VALUES(?,?,?,?,?,?)""",(owner,name,bank,kind,currency,note)).lastrowid
    db.execute("INSERT INTO manual_mark(account,valued,balance,share,rate) VALUES(?,?,?,?,?)",
               (ident,valued.isoformat(),str(balance),str(share),rate))
    if creating and kind=="Crédit" and form.get("credit_create_schedule")=="yes":
        from . import schedule
        source=form.get("credit_source","")
        if not db.execute("SELECT 1 FROM manual_account WHERE id=? AND owner=? AND archived=0 AND currency=? AND kind IN ('Courant','Joint')",(source,owner,currency)).fetchone():
            raise ValueError("Compte de prélèvement incompatible.")
        start=date.fromisoformat(form["credit_start"])
        if start<date.today():
            raise ValueError("La première échéance doit être aujourd’hui ou ultérieure.")
        item=schedule.handle(db,owner,dict(action="plan_new",scope_profile=str(owner),
            period=start.isoformat()[:7],starts=start.isoformat(),end_month=form.get("credit_end",""),
            unlimited="yes" if not form.get("credit_end") else "",kind="Dépense",name=name,
            account=source,destination="",category="Crédit",note="Mensualité du crédit",
            amount=form["credit_amount"],due=str(start.day),enabled="yes"))
        db.execute("UPDATE manual_account SET credit_schedule=? WHERE id=?",(item,ident))


def current_balance(db, owner, account, latest, kind, today=None):
    """Full account balance, before applying personal ownership share."""
    today = today or date.today().isoformat()
    movements = Decimal(0)
    count = 0
    if kind not in NON_CASH:
        for entry in db.execute("""SELECT e.amount FROM bank_entry e
            JOIN bank_batch b ON b.id=e.batch JOIN manual_account a ON a.id=b.account
            WHERE a.owner=? AND a.id=? AND b.state='active'
            AND (e.booked>? OR (e.booked=? AND EXISTS(
                SELECT 1 FROM declared_expense d WHERE d.entry=e.id AND d.after_mark=?)))
            AND e.booked<=?""",
            (owner,account,latest["valued"],latest["valued"],latest["id"],today)):
            movements += Decimal(entry["amount"])
            count += 1
    return Decimal(latest["balance"])+movements, movements, count


def payment_default(db, owner):
    return db.execute("SELECT id FROM manual_account WHERE owner=? AND archived=0 AND payment_default=1 AND kind IN ('Courant','Joint')", (owner,)).fetchone()


def overview(db, owner):
    accounts, totals = [], {}
    for row in db.execute("SELECT * FROM manual_account WHERE owner=? ORDER BY archived,name",(owner,)):
        history = db.execute("SELECT * FROM manual_mark WHERE account=? ORDER BY valued DESC,id DESC",
                             (row["id"],)).fetchall()
        latest = history[0]
        balance, movements, count = current_balance(db, owner, row["id"], latest, row["kind"])
        pending=Decimal(0)
        if row["kind"] not in NON_CASH:
            pending=sum((Decimal(d[0]) for d in db.execute("""SELECT d.amount FROM declared_expense d
                JOIN expense_envelope x ON x.id=d.envelope WHERE x.owner=? AND x.account=?
                AND d.entry IS NULL AND d.included_in_balance=0 AND (d.booked>? OR d.after_mark=?) AND d.booked<=?""",
                (owner,row["id"],latest["valued"],latest["id"],date.today().isoformat()))),Decimal(0))
        if row["kind"] not in NON_CASH:
            from .schedule import execution_adjustment
            balance += execution_adjustment(db,owner,row["id"],latest,date.today().isoformat())
            balance += repayment_adjustment(db,owner,row["id"],latest)
        estimated=balance-pending
        amount = (balance*Decimal(latest["share"])/100).quantize(
            Decimal(".01"), rounding=ROUND_HALF_UP)
        if row["kind"] in LIABILITIES:
            amount = -amount
        accounts.append(dict(row, repayments=db.execute("SELECT r.*,a.name account_name FROM debt_repayment r JOIN manual_account a ON a.id=r.account WHERE r.debt=? ORDER BY r.booked DESC,r.id DESC",(row["id"],)).fetchall() if row["kind"] in NON_CASH else [], history=history, latest=latest, amount=amount, balance=balance, estimated_balance=estimated, pending_expenses=pending, movements=movements, movement_count=count))
        if not row["archived"]:
            group = totals.setdefault(row["currency"], dict(gross=Decimal(0), debt=Decimal(0), net=Decimal(0)))
            group["gross"] += max(0,amount)
            group["debt"] -= min(0,amount)
            group["net"] += amount
    return dict(rows=accounts, totals=totals, kinds=KINDS, today=date.today().isoformat())


def repay(db,owner,form):
    if str(owner)!=form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    debt=db.execute("SELECT * FROM manual_account WHERE id=? AND owner=? AND archived=0 AND kind IN ('Dette','Dette personnelle','Créance personnelle')",(form.get("debt"),owner)).fetchone()
    if not debt:
        raise ValueError("Dette ou créance indisponible.")
    account=db.execute("SELECT * FROM manual_account WHERE id=? AND owner=? AND archived=0 AND kind IN ('Courant','Joint') AND currency=?",(form.get("account"),owner,debt["currency"])).fetchone()
    if not account:
        raise ValueError("Compte incompatible.")
    latest=db.execute("SELECT * FROM manual_mark WHERE account=? ORDER BY valued DESC,id DESC LIMIT 1",(debt["id"],)).fetchone()
    amount=number(form["amount"])
    booked=date.fromisoformat(form["booked"]).isoformat()
    if not 0<amount<=Decimal(latest["balance"]) or booked<latest["valued"] or booked>date.today().isoformat():
        raise ValueError("Montant ou date de remboursement invalide.")
    included=form.get("included")=="yes"
    reference=db.execute("SELECT * FROM manual_mark WHERE account=? ORDER BY valued DESC,id DESC LIMIT 1",(account["id"],)).fetchone()
    if not included and booked<reference["valued"]:
        raise ValueError("Ce remboursement précède le solde de référence. Indiquez s’il est déjà inclus.")
    note=form.get("note","").strip()
    if len(note)>500:
        raise ValueError("Commentaire trop long.")
    db.execute("INSERT INTO debt_repayment(debt,account,booked,amount,note,included,reference_mark) VALUES(?,?,?,?,?,?,?)",(debt["id"],account["id"],booked,str(amount),note,int(included),reference["id"]))
    db.execute("INSERT INTO manual_mark(account,valued,balance,share,rate) VALUES(?,?,?,?,?)",(debt["id"],booked,str(Decimal(latest["balance"])-amount),latest["share"],latest["rate"]))


def repayment_adjustment(db,owner,account,latest):
    total=Decimal(0)
    for r in db.execute("""SELECT r.*,d.kind FROM debt_repayment r JOIN manual_account d ON d.id=r.debt
        WHERE d.owner=? AND r.account=? AND r.included=0 AND r.entry IS NULL
        AND r.booked<=? AND (r.booked>? OR (r.booked=? AND r.reference_mark=?))""",
        (owner,account,date.today().isoformat(),latest["valued"],latest["valued"],latest["id"])):
        total+=Decimal(r["amount"])*(1 if r["kind"]=="Créance personnelle" else -1)
    return total
