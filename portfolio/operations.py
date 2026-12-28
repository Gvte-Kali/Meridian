"""Manual holdings only. Accounting currency remains EUR."""
import re
from datetime import date, datetime, UTC
from decimal import Decimal as D, ROUND_HALF_UP


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS whole_security(
        holding INTEGER PRIMARY KEY REFERENCES holding)""")
    db.execute("""CREATE TABLE IF NOT EXISTS conversion_note(
        id INTEGER PRIMARY KEY, holding INTEGER NOT NULL REFERENCES holding,
        movement INTEGER UNIQUE REFERENCES movement, currency TEXT NOT NULL,
        original TEXT NOT NULL, rate TEXT NOT NULL, effective TEXT NOT NULL,
        source TEXT NOT NULL, euros TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS share_split(
        holding INTEGER NOT NULL REFERENCES holding, effective TEXT NOT NULL,
        original TEXT NOT NULL, result TEXT NOT NULL, ratio_new INTEGER NOT NULL,
        ratio_old INTEGER NOT NULL, source TEXT NOT NULL,
        recorded TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(holding,effective))""")


def documented(form):
    source = form.get("evidence","").strip()
    try:
        effective = date.fromisoformat(form.get("effective",""))
    except ValueError:
        raise ValueError("Date de l’opération requise.") from None
    if effective>date.today() or not 1<=len(source)<=160 or not source.isprintable():
        raise ValueError("Indiquez une date non future et une source.")
    return effective.isoformat(),source


def conversion(form,original):
    from .ledger import number
    code = form.get("currency","EUR").strip().upper()
    if code=="EUR":
        if form.get("fx"):
            raise ValueError("Retirez le taux pour une opération en euros.")
        return original,None
    if not re.fullmatch("[A-Z]{3}",code):
        raise ValueError("Code devise à trois lettres requis.")
    effective,source = documented(form)
    rate = number(form.get("fx",""))
    euros = (original*rate).quantize(D("0.0000000001"),rounding=ROUND_HALF_UP)
    if euros<=0 or euros>=10**12:
        raise ValueError("Montant converti hors limites.")
    return euros,(code,str(original),str(rate),effective,source,str(euros))


def record(db,holding,movement,note):
    if note:
        db.execute("""INSERT INTO conversion_note(holding,movement,currency,original,rate,effective,source,euros)
            VALUES(?,?,?,?,?,?,?,?)""",(holding,movement,*note))


def require_whole(units):
    if units!=units.to_integral_value():
        raise ValueError("Seuls les titres entiers sont autorisés pour cette position.")


def change(db,owner,form):
    if str(owner)!=form["scope_profile"]:
        raise ValueError("Profil modifié.")
    row = db.execute("""SELECT h.id,h.units FROM holding h JOIN book b ON h.book=b.id
        WHERE b.owner=? AND h.book=? AND h.isin=?""",(owner,form["book"],form["isin"])).fetchone()
    if not row:
        raise ValueError("Position manuelle introuvable.")
    ident,units = row["id"],D(row["units"])
    if form["action"]=="whole":
        if form.get("whole")=="yes":
            require_whole(units)
            db.execute("INSERT OR IGNORE INTO whole_security VALUES(?)",(ident,))
        else:
            db.execute("DELETE FROM whole_security WHERE holding=?",(ident,))
        return
    effective,source = documented(form)
    previous = db.execute("SELECT max(effective) FROM share_split WHERE holding=?",(ident,)).fetchone()[0]
    if (previous and previous>=effective) or form.get("confirm")!="yes" or units<=0:
        raise ValueError("Confirmez une opération nouvelle, dans l’ordre chronologique.")
    if form.get("expected")!=str(units):
        raise ValueError("La quantité a changé. Rechargez la position.")
    if not all(re.fullmatch("[1-9][0-9]{0,5}",form[k]) for k in ("new","old")):
        raise ValueError("Deux nombres entiers positifs sont nécessaires.")
    new,old = int(form["new"]),int(form["old"])
    scaled = units*new*10**10
    if new==old or scaled%old:
        raise ValueError("Ratio inchangé ou fraction non représentable à dix décimales.")
    result = units*new/old
    if result>=10**12:
        raise ValueError("Quantité hors limites.")
    if db.execute("SELECT 1 FROM whole_security WHERE holding=?",(ident,)).fetchone():
        require_whole(result)
    db.execute("""INSERT INTO share_split(holding,effective,original,result,ratio_new,ratio_old,source,recorded)
        VALUES(?,?,?,?,?,?,?,?)""",(ident,effective,str(units),str(result),new,old,source,
        datetime.now(UTC).isoformat(timespec="microseconds")))
    db.execute("UPDATE holding SET units=? WHERE id=?",(str(result),ident))


def annotate(db,owner,rows):
    for table,field in (("conversion_note","conversions"),("share_split","splits")):
        for record in db.execute(f"""SELECT x.*,h.book,h.isin FROM {table} x
                JOIN holding h ON h.id=x.holding JOIN book b ON b.id=h.book
                WHERE b.owner=? ORDER BY x.effective DESC""",(owner,)):
            pos = rows[record["book"],record["isin"]]
            pos.setdefault(field,[]).append(dict(record))

def valid_after_split(position, quote):
    if not position.get("splits"):
        return True
    latest = position["splits"][0]
    if "session" in quote.keys():
        return quote["session"]>=latest["effective"]
    recorded = datetime.fromisoformat(latest["recorded"])
    if recorded.tzinfo is None:
        recorded = recorded.replace(tzinfo=UTC)
    return datetime.fromisoformat(quote["at"])>recorded
