"""Local, opt-in exact normalized label rules."""
import unicodedata
from decimal import Decimal

def normalize(label):
    return " ".join(unicodedata.normalize("NFKC",label).casefold().split())

def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS merchant_rule(
        id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES profile(id),
        label TEXT NOT NULL, category INTEGER NOT NULL REFERENCES expense_category(id),
        enabled INTEGER NOT NULL DEFAULT 1, UNIQUE(owner,label))""")

def rules(db,owner):
    return db.execute("""SELECT r.*,c.name category_name FROM merchant_rule r JOIN expense_category c ON c.id=r.category WHERE r.owner=? ORDER BY r.label""",(owner,)).fetchall()

def remember(db,owner,label,category):
    key=normalize(label)
    if not key:
        raise ValueError("Un libellé bancaire est nécessaire.")
    if not db.execute("SELECT 1 FROM expense_category WHERE id=? AND owner=? AND archived=0",(category,owner)).fetchone():
        raise ValueError("Catégorie indisponible.")
    db.execute("""INSERT INTO merchant_rule(owner,label,category) VALUES(?,?,?)
        ON CONFLICT(owner,label) DO UPDATE SET category=excluded.category,enabled=1""",(owner,key,category))

def handle(db,owner,form):
    if str(owner)!=form.get("scope_profile"):
        raise ValueError("Profil modifié.")
    ident=form["rule"]
    if form["action"]=="merchant_toggle":
        result=db.execute("UPDATE merchant_rule SET enabled=1-enabled WHERE id=? AND owner=?",(ident,owner))
    elif form["action"]=="merchant_delete":
        result=db.execute("DELETE FROM merchant_rule WHERE id=? AND owner=?",(ident,owner))
    else:
        category=form["category"]
        if not db.execute("SELECT 1 FROM expense_category WHERE id=? AND owner=? AND archived=0",(category,owner)).fetchone():
            raise ValueError("Catégorie indisponible.")
        result=db.execute("UPDATE merchant_rule SET category=? WHERE id=? AND owner=?",(category,ident,owner))
    if not result.rowcount:
        raise ValueError("Règle indisponible.")

def apply(db,owner,batch):
    mapping={r["label"]:r["category"] for r in db.execute("""SELECT r.label,r.category FROM merchant_rule r
        JOIN expense_category c ON c.id=r.category WHERE r.owner=? AND c.owner=? AND r.enabled=1 AND c.archived=0""",(owner,owner))}
    for e in db.execute("""SELECT e.id,e.label,e.amount FROM bank_entry e JOIN bank_batch b ON b.id=e.batch
        JOIN manual_account a ON a.id=b.account WHERE b.id=? AND b.state='active' AND a.owner=?
        AND e.category='À classer' AND e.expense_category IS NULL AND (a.tracking_start='' OR e.booked>=a.tracking_start)
        AND NOT EXISTS(SELECT 1 FROM declared_expense WHERE entry=e.id)
        AND NOT EXISTS(SELECT 1 FROM paid WHERE entry=e.id)
        AND NOT EXISTS(SELECT 1 FROM partial_payment WHERE entry=e.id)""",(batch,owner)).fetchall():
        category=mapping.get(normalize(e["label"]))
        if category and Decimal(e["amount"])<0:
            db.execute("UPDATE bank_entry SET category='Dépense variable',expense_category=? WHERE id=?",(category,e["id"]))
