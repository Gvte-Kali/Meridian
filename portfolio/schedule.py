"""Versioned monthly plans, matched only on explicit confirmation."""

import calendar
from datetime import date, timedelta
from decimal import Decimal
from . import journal, budget, terms
from .bank_csv import money

KINDS = ("Dépense", "Virement interne", "Épargne", "Plan d’épargne", "Salaire", "Contribution")


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS budget_cycle(
        owner INTEGER PRIMARY KEY REFERENCES profile, mode TEXT NOT NULL, day INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS budget_cycle_version(owner INTEGER NOT NULL REFERENCES profile, period TEXT NOT NULL, mode TEXT NOT NULL, day INTEGER NOT NULL, PRIMARY KEY(owner,period))""")
    db.execute(
        """CREATE TABLE IF NOT EXISTS recurring(
        id INTEGER PRIMARY KEY, owner INTEGER NOT NULL REFERENCES profile,
        account INTEGER NOT NULL REFERENCES manual_account, destination INTEGER REFERENCES manual_account,
        name TEXT NOT NULL, kind TEXT NOT NULL, category TEXT NOT NULL,
        variable INTEGER NOT NULL, starts TEXT NOT NULL, ends TEXT, note TEXT NOT NULL)"""
    )
    db.execute("""CREATE TABLE IF NOT EXISTS recurrence_version(
        item INTEGER NOT NULL REFERENCES recurring, period TEXT NOT NULL,
        amount TEXT NOT NULL, due INTEGER NOT NULL, enabled INTEGER NOT NULL,
        PRIMARY KEY(item,period))""")
    db.execute("""CREATE TABLE IF NOT EXISTS recurrence_override(
        item INTEGER NOT NULL REFERENCES recurring, period TEXT NOT NULL,
        amount TEXT NOT NULL, due INTEGER NOT NULL, enabled INTEGER NOT NULL,
        PRIMARY KEY(item,period))""")
    db.execute(
        """CREATE TABLE IF NOT EXISTS paid(
        item INTEGER NOT NULL REFERENCES recurring, period TEXT NOT NULL,
        entry INTEGER UNIQUE NOT NULL REFERENCES bank_entry, PRIMARY KEY(item,period))"""
    )
    db.execute("""CREATE TABLE IF NOT EXISTS confirmed_occurrence(item INTEGER NOT NULL REFERENCES recurring, period TEXT NOT NULL, PRIMARY KEY(item,period))""")
    db.execute("""CREATE TABLE IF NOT EXISTS partial_payment(item INTEGER NOT NULL REFERENCES recurring, period TEXT NOT NULL, entry INTEGER UNIQUE NOT NULL REFERENCES bank_entry)""")
    # Envelope migration needs payment tables for safe historical backfill.
    from . import envelopes
    envelopes.migrate(db)

    if "refund_envelope" not in {r[1] for r in db.execute("PRAGMA table_info(recurring)")}:
        db.execute("ALTER TABLE recurring ADD COLUMN refund_envelope INTEGER REFERENCES expense_envelope(id)")

    db.execute("""CREATE TABLE IF NOT EXISTS occurrence_execution(item INTEGER NOT NULL REFERENCES recurring, period TEXT NOT NULL, executed TEXT NOT NULL, PRIMARY KEY(item,period))""")

    for column in ("source_mark","destination_mark"):
        if column not in {r[1] for r in db.execute("PRAGMA table_info(occurrence_execution)")}:
            db.execute(f"ALTER TABLE occurrence_execution ADD COLUMN {column} INTEGER")

    def additional(row, old, end):
        month = old.isoformat()[:7]
        rule = rule_at(db,row["id"],month)
        if rule and rule["enabled"]:
            when = due(month,rule["due"])
            if old < when and when.isoformat() >= row["starts"]:
                return [when.isoformat()]
        return []
    terms.migrate(db,"recurring",additional)


def rule_at(db,item,month):
    return db.execute("""SELECT due,enabled FROM recurrence_override WHERE item=? AND period=?""",
                      (item,month)).fetchone() or db.execute(
        "SELECT due,enabled FROM recurrence_version WHERE item=? AND period<=? ORDER BY period DESC LIMIT 1",
        (item,month)).fetchone()


def duration(db,owner,form):
    row = db.execute("SELECT * FROM recurring WHERE owner=? AND id=?",(owner,form["item"])).fetchone()
    if not row:
        raise ValueError("Échéance inconnue.")
    end = terms.parse(form)
    if row["refund_envelope"] and (not end or end.isoformat()[:7]!=row["starts"][:7]):
        raise ValueError("Un remboursement d’enveloppe doit rester ponctuel.")
    terms.validate(row,end,form)
    if end:
        month = end.isoformat()[:7]
        rule = rule_at(db,row["id"],month)
        if not rule or due(month,rule["due"]).isoformat() < row["starts"]:
            raise ValueError("Aucun prélèvement sur cette période.")
        if db.execute("""SELECT 1 FROM paid WHERE item=:item AND period>:month
                UNION ALL SELECT 1 FROM partial_payment WHERE item=:item AND period>:month
                UNION ALL SELECT 1 FROM confirmed_occurrence WHERE item=:item AND period>:month""",
                dict(item=row["id"],month=month)).fetchone():
            raise ValueError("Une échéance ultérieure est déjà confirmée ou rapprochée.")
    db.execute("UPDATE recurring SET ends=? WHERE id=? AND owner=?",
               (end.isoformat() if end else None,row["id"],owner))


def timing(db,item):
    return [dict(r) for r in db.execute("""SELECT period,due,enabled,0 once_only FROM recurrence_version WHERE item=?
          UNION ALL SELECT period,due,enabled,1 FROM recurrence_override WHERE item=?
          ORDER BY period DESC,once_only DESC""",(item,item))]



def payments(db, item, period):
    return db.execute("""SELECT e.id,e.booked,e.amount,e.category FROM bank_entry e
        JOIN bank_batch b ON b.id=e.batch WHERE b.state='active' AND e.id IN
        (SELECT entry FROM paid WHERE item=? AND period=? UNION
         SELECT entry FROM partial_payment WHERE item=? AND period=?) ORDER BY e.booked,e.id""",
        (item,period,item,period)).fetchall()


def shift_month(month, offset):
    y,m = map(int,month.split("-"))
    y,m = divmod(y*12+m-1+offset,12)
    return f"{y:04d}-{m+1:02d}"


def cycle_settings(db, owner):
    row = db.execute("SELECT mode,day FROM budget_cycle WHERE owner=?", (owner,)).fetchone()
    base = dict(row) if row else dict(mode="civil",day=1)
    base["versions"] = [dict(v) for v in db.execute("SELECT period,mode,day FROM budget_cycle_version WHERE owner=? ORDER BY period",(owner,))]
    return base


def cycle_start(month, settings):
    selected = settings
    for version in settings.get("versions", []):
        if version["period"] <= month:
            selected = version
    mode, day = selected["mode"], selected["day"]
    return due(shift_month(month,-1) if mode=="end" else month, 1 if mode=="civil" else day)


def cycle_bounds(month, settings):
    return cycle_start(month,settings),cycle_start(shift_month(month,1),settings)


def legacy_cycle_bounds(month, settings):
    mode,day = settings["mode"],settings["day"]
    if mode=="civil":
        return due(month,1),due(shift_month(month,1),1)
    first = shift_month(month,-1) if mode=="end" else month
    return due(first,day),due(shift_month(first,1),day)


def cycle_month(day, settings):
    month = day.isoformat()[:7]
    if settings.get("versions"):
        for offset in (-1,0,1,2):
            candidate=shift_month(month,offset)
            start,end=cycle_bounds(candidate,settings)
            if start<=day<end:
                return candidate
    if settings["mode"] == "civil":
        return month
    if day < due(month, settings["day"]):
        month = shift_month(month,-1)
    return shift_month(month,1) if settings["mode"] == "end" else month


def due(month, day):
    first = date.fromisoformat(month + "-01")
    return first.replace(day=min(day, calendar.monthrange(first.year, first.month)[1]))


def occurrences(db, owner, month):
    return db.execute(
        """SELECT r.*,COALESCE(o.amount,v.amount) amount,COALESCE(o.enabled,v.enabled) enabled,COALESCE(o.due,v.due) due,o.item IS NOT NULL overridden,a.name bank,a.currency,
        p.entry,e.amount actual,e.booked FROM recurring r JOIN manual_account a ON a.id=r.account
        JOIN recurrence_version v ON v.item=r.id
        LEFT JOIN recurrence_override o ON o.item=r.id AND o.period=?
        LEFT JOIN paid p ON p.item=r.id AND p.period=?
        LEFT JOIN bank_entry e ON e.id=p.entry
        WHERE r.owner=? AND a.owner=r.owner AND a.archived=0
        AND (r.destination IS NULL OR EXISTS (SELECT 1 FROM manual_account d
          WHERE d.id=r.destination AND d.owner=r.owner AND d.archived=0 AND d.currency=a.currency))
        AND v.period=(SELECT max(period) FROM recurrence_version
        WHERE item=r.id AND period<=?) AND (r.ends IS NULL OR r.ends>=?)""",
        (month, month, owner, month, month + "-01"),
    ).fetchall()


def handle(db, owner, form):
    if str(owner) != form["scope_profile"]:
        raise ValueError("Profil modifié.")
    action = form["action"]
    if action == "transfer_once":
        booked = date.fromisoformat(form["booked"])
        stamp = booked.isoformat()
        from . import envelopes
        refund = form.get("refund_envelope") or None
        if refund:
            period = cycle_month(booked,cycle_settings(db,owner))
            env = next((e for e in envelopes.view(db,owner,period)["rows"] if str(e["id"])==refund and str(e["account"])==form["account"] and not e["account_archived"] and not e["category_archived"] and e["starts"]<=stamp and (not e["ends"] or stamp<=e["ends"])),None)
            if not env or booked>date.today():
                raise ValueError("Enveloppe indisponible pour ce remboursement.")
        item = handle(db,owner,dict(action="plan_new",scope_profile=str(owner),
            period=stamp[:7],starts=stamp,ends=stamp,
            kind="Virement interne",name=form.get("name","").strip() or "Virement ponctuel",
            account=form["account"],destination=form["destination"],category="",note="",
            amount=form["amount"],due=str(booked.day),enabled="yes"))
        if refund:
            db.execute("UPDATE recurring SET refund_envelope=? WHERE id=? AND owner=?",(refund,item,owner))
        return
    if action == "plan_duration":
        return duration(db,owner,form)
    month = budget.period(form["period"])
    if action == "cycle_save":
        mode = form.get("mode")
        raw = form.get("cycle_day","")
        if mode not in ("civil","start","middle","end") or not raw.isascii() or not raw.isdigit() or len(raw)>2 or not 1<=int(raw)<=31:
            raise ValueError("Cycle de salaire invalide.")
        settings=cycle_settings(db,owner)
        effective=form.get("effective_period","").strip()
        if effective:
            effective=budget.period(effective)
            if effective < cycle_month(date.today(),settings):
                raise ValueError("Le changement ne peut pas modifier un cycle passé.")
            proposed=dict(settings,versions=sorted([v for v in settings["versions"] if v["period"]!=effective]+[dict(period=effective,mode=mode,day=int(raw))],key=lambda v:v["period"]))
            for p in (shift_month(effective,-1),effective):
                start,end=cycle_bounds(p,proposed)
                if start>=end:
                    raise ValueError("Ce changement crée un cycle vide ou inversé.")
            db.execute("INSERT INTO budget_cycle_version VALUES(?,?,?,?) ON CONFLICT(owner,period) DO UPDATE SET mode=excluded.mode,day=excluded.day",(owner,effective,mode,int(raw)))
        elif not settings["versions"] and not db.execute("SELECT 1 FROM budget_cycle WHERE owner=?",(owner,)).fetchone():
            db.execute("INSERT INTO budget_cycle VALUES(?,?,?)",(owner,mode,int(raw)))
        else:
            raise ValueError("Indiquez le premier mois du nouveau cycle.")
        return
    if action == "plan_version" and form.get("effective_period"):
        month=budget.period(form["effective_period"])
    if action == "plan_new":
        try:
            start = date.fromisoformat(form["starts"])
            end = terms.parse(form)
        except ValueError:
            raise ValueError("Dates invalides.") from None
        month = start.isoformat()[:7]
        kind, name = form["kind"], form["name"].strip()
        dest = form.get("destination") or None
        valid = {
            str(r[0]): r[1]
            for r in db.execute(
                """SELECT id,currency FROM manual_account
                 WHERE owner=? AND archived=0 AND kind NOT IN ('Dette','Crédit','Dette personnelle','Créance personnelle')""",
                (owner,),
            )
        }
        account = form["account"]
        if (
            not name
            or len(name) > 100
            or kind not in KINDS
            or account not in valid
            or (kind == "Virement interne" and not dest)
            or (
                dest
                and (
                    kind not in ("Virement interne","Épargne")
                    or dest == account
                    or valid.get(dest) != valid[account]
                )
            )
            or (end and end < start)
            or len(form["category"]) > 80
            or len(form["note"]) > 500
        ):
            raise ValueError(
                "Vérifiez les dates, les comptes et les champs de l’échéance."
            )
        item = db.execute(
            """INSERT INTO recurring(owner,account,destination,name,kind,category,
            variable,starts,ends,note) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                owner,
                account,
                dest,
                name,
                kind,
                form["category"],
                int(form.get("variable") == "yes"),
                start.isoformat(),
                end.isoformat() if end else None,
                form["note"],
            ),
        ).lastrowid
    else:
        row = next(
            (r for r in occurrences(db, owner, month) if str(r["id"]) == form["item"]),
            None,
        )
        if not row:
            raise ValueError("Échéance inconnue.")
        item = row["id"]
        when = due(month, row["due"]).isoformat()
        if when < row["starts"] or (row["ends"] and when > row["ends"]):
            raise ValueError("Échéance hors période.")
        if action == "plan_delete" and when <= date.today().isoformat():
            raise ValueError("Impossible de supprimer une échéance passée.")
        if action == "plan_delete" or (action == "plan_version" and form.get("edit_scope") != "once"):
            if db.execute("""SELECT 1 FROM paid WHERE item=? AND period>=?
                    UNION ALL SELECT 1 FROM partial_payment WHERE item=? AND period>=?
                    UNION ALL SELECT 1 FROM confirmed_occurrence WHERE item=? AND period>=?""",
                    (item,month,item,month,item,month)).fetchone():
                raise ValueError("Dissociez les paiements concernés avant modification.")
        if action == "plan_delete":
            # Keep all previous versions, exceptions and reconciliations.
            end = date.fromisoformat(month+"-01") - timedelta(days=1)
            db.execute("UPDATE recurring SET ends=? WHERE id=? AND owner=?", (end.isoformat(),item,owner))
            return
        if action == "plan_confirm":
            if not row["enabled"]:
                raise ValueError("Cette échéance est désactivée.")
            if payments(db,item,month):
                raise ValueError("Cette échéance est déjà rapprochée.")
            if row["variable"] and row["kind"] == "Dépense":
                raise ValueError("Rapprochez les transactions réelles pour une dépense variable.")
            db.execute("INSERT OR IGNORE INTO confirmed_occurrence VALUES(?,?)",(item,month))
            if form.get("quick_execution")=="yes":
                def mark(account):
                    latest=db.execute("SELECT id FROM manual_mark WHERE account=? ORDER BY valued DESC,id DESC LIMIT 1",(account,)).fetchone()
                    return latest[0] if latest else None
                db.execute("INSERT OR IGNORE INTO occurrence_execution(item,period,executed,source_mark,destination_mark) VALUES(?,?,?,?,?)",(item,month,date.today().isoformat(),mark(row["account"]),mark(row["destination"])))
            return
        if action == "plan_unpay":
            db.execute("DELETE FROM occurrence_execution WHERE item=? AND period=?",(item,month))
            db.execute("DELETE FROM confirmed_occurrence WHERE item=? AND period=?",(item,month))
            db.execute("DELETE FROM paid WHERE item=? AND period=?", (item, month))
            db.execute("DELETE FROM partial_payment WHERE item=? AND period=?", (item,month))
            return
        if action == "plan_pay":
            if db.execute("SELECT 1 FROM declared_expense WHERE entry=?",(form["entry"],)).fetchone():
                raise ValueError("Cette transaction confirme déjà une dépense déclarée.")
            if not row["enabled"] or not any(
                str(e["id"]) == form["entry"] for e in choices(db, owner, row, month)
            ):
                raise ValueError("Paiement indisponible.")
            db.execute("DELETE FROM occurrence_execution WHERE item=? AND period=?",(item,month))
            db.execute("DELETE FROM confirmed_occurrence WHERE item=? AND period=?",(item,month))
            table = "partial_payment" if row["variable"] and row["kind"]=="Dépense" else "paid"
            db.execute(f"INSERT INTO {table} VALUES(?,?,?)", (item, month, form["entry"]))
            return
        if month < date.today().isoformat()[:7] or payments(db,item,month) or db.execute("SELECT 1 FROM confirmed_occurrence WHERE item=? AND period=?",(item,month)).fetchone():
            raise ValueError("Mois passé ou déjà rapproché.")
    amount = money(form["amount"])
    day = form["due"]
    if (
        amount <= 0
        or not day.isascii()
        or not day.isdigit()
        or len(day) > 2
        or not 1 <= int(day) <= 31
    ):
        raise ValueError("Montant positif et jour de 1 à 31 requis.")
    if action=="plan_new" and end and due(end.isoformat()[:7],int(day)) < start:
        raise ValueError("Aucun prélèvement sur cette période.")
    once = action == "plan_version" and form.get("edit_scope") == "once"
    table = "recurrence_override" if once else "recurrence_version"
    if action == "plan_version" and not once:
        db.execute("DELETE FROM recurrence_override WHERE item=? AND period=?", (item,month))
    db.execute(
        f"""INSERT INTO {table} VALUES(?,?,?,?,?)
        ON CONFLICT(item,period) DO UPDATE SET amount=excluded.amount,
        due=excluded.due,enabled=excluded.enabled""",
        (item, month, str(amount), int(day), int(form.get("enabled") == "yes")),
    )

    return item


def choices(db, owner, row, month):
    if row["entry"] is not None:
        return []
    settings = cycle_settings(db,owner)
    start,end = cycle_bounds(cycle_month(due(month,row["due"]),settings),settings)
    return [
        e
        for e in journal.entries(
            db,
            owner,
            """ AND a.id=? AND e.booked >= ? AND e.booked < ?
            AND NOT EXISTS(SELECT 1 FROM declared_expense WHERE entry=e.id)
            AND NOT EXISTS(SELECT 1 FROM partial_payment WHERE entry=e.id)
            AND NOT EXISTS(SELECT 1 FROM paid WHERE entry=e.id) ORDER BY e.booked""",
            (row["account"], start.isoformat(), end.isoformat()),
        )
        if (Decimal(e["amount"]) > 0) == (row["kind"] in ("Salaire","Contribution"))
        and (not e["category"].startswith("Interne #") or (
            row["kind"] in ("Virement interne","Épargne") and journal.entries(
                db, owner, " AND e.id=? AND a.id=? AND e.category=?",
                (e["category"].split("#")[1], row["destination"], f"Interne #{e['id']}"))))
        and (row["kind"] != "Plan d’épargne" or e["category"] in ("Plan", "Achat de titres", "À classer"))
        and (
            row["kind"] in ("Virement interne", "Épargne", "Plan d’épargne")
            or not e["category"].startswith(("Interne #", "Virement"))
        )
    ]


def settlement(row, linked):
    variable = row["variable"] and row["kind"] == "Dépense"
    actual = sum((abs(Decimal(e["amount"])) for e in linked), Decimal(0))
    amount = Decimal(row["amount"])
    remaining = max(Decimal(0), amount-actual) if variable else Decimal(0) if linked else amount
    return variable, actual, remaining


def calendar_view(db, owner, month, use_cycle=False):
    lines, totals = [], {}
    settings = cycle_settings(db,owner) if use_cycle else dict(mode="civil",day=1)
    start,end = cycle_bounds(month,settings)
    periods=[]
    p=start.isoformat()[:7]
    while p <= (end-timedelta(days=1)).isoformat()[:7]:
        periods.append(p)
        p=shift_month(p,1)
    for period,row in ((p,r) for p in periods for r in occurrences(db,owner,p)):
        when = due(period,row["due"]).isoformat()
        if not start.isoformat() <= when < end.isoformat():
            continue
        if when < row["starts"] or (row["ends"] and when > row["ends"]):
            continue
        linked = payments(db,row["id"],period)
        variable, actual, remaining = settlement(row, linked)
        confirmed = bool(db.execute("SELECT 1 FROM confirmed_occurrence WHERE item=? AND period=?",(row["id"],period)).fetchone())
        execution = db.execute("SELECT executed FROM occurrence_execution WHERE item=? AND period=?",(row["id"],period)).fetchone() if confirmed else None
        if confirmed:
            remaining = Decimal(0)
        paid = confirmed or bool(linked) and not remaining
        lines.append(
            dict(
                row,
                when=when,
                timing=timing(db,row["id"]),
                overrun=max(Decimal(0),actual-Decimal(row["amount"])), destination_name=next((a[0] for a in db.execute("SELECT name FROM manual_account WHERE id=? AND owner=?", (row["destination"],owner))),None), period=period, confirmed=confirmed, executed=execution[0] if execution else None, linked=linked, actual_total=actual, remaining=remaining, settled=paid,
                options=(
                    choices(db, owner, row, period)
                    if row["enabled"] and (execution or not confirmed and (not paid or variable))
                    else []
                ),
            )
        )
        if not row["enabled"]:
            continue
        t = totals.setdefault(
            row["currency"],
            dict(
                salary=Decimal(0),
                contributions=Decimal(0),
                out=Decimal(0),
                actual=Decimal(0),
                remaining=Decimal(0),
                accounts={},
                funding={},
                savings=Decimal(0),
                investments=Decimal(0),
                transfers=Decimal(0),
            ),
        )
        amount = Decimal(row["amount"])
        f = t["funding"].setdefault(row["account"], dict(name=row["bank"], income=Decimal(0), contributions=Decimal(0), outgoing=Decimal(0), incoming=Decimal(0), transfers=Decimal(0)))
        if row["kind"] == "Salaire":
            t["salary"] += amount
            f["income"] += amount
        elif row["kind"] == "Contribution":
            t["contributions"] += amount
            f["contributions"] += amount
        elif row["kind"] == "Virement interne":
            t["transfers"] += amount
            f["transfers"] += amount
            dest = db.execute("SELECT id,name,currency FROM manual_account WHERE id=? AND owner=? AND archived=0", (row["destination"],owner)).fetchone()
            if dest and dest["currency"]==row["currency"]:
                target = t["funding"].setdefault(dest["id"], dict(name=dest["name"], income=Decimal(0), contributions=Decimal(0), outgoing=Decimal(0), incoming=Decimal(0), transfers=Decimal(0)))
                target["incoming"] += amount
        else:
            f["outgoing"] += amount
            if row["kind"]=="Épargne" and row["destination"]:
                dest=db.execute("SELECT id,name FROM manual_account WHERE id=? AND owner=? AND archived=0",(row["destination"],owner)).fetchone()
                if dest:
                    target=t["funding"].setdefault(dest["id"],dict(name=dest["name"],income=Decimal(0),contributions=Decimal(0),outgoing=Decimal(0),incoming=Decimal(0),transfers=Decimal(0)))
                    target["incoming"]+=amount
            if row["kind"] in ("Épargne", "Plan d’épargne"):
                t["savings"] += amount
            if row["kind"] == "Plan d’épargne":
                t["investments"] += amount
            t["out"] += amount
            t["actual"] += actual
            if remaining:
                t["remaining"] += remaining
                label = f"{row['bank']} (#{row['account']})"
                t["accounts"][label] = t["accounts"].get(label, Decimal(0)) + remaining
        t["free"] = t["salary"] + t["contributions"] - t["out"]
        t["variance"] = t["actual"] + t["remaining"] - t["out"]
    if use_cycle:
        from . import envelopes
        for e in envelopes.view(db,owner,month)["rows"]:
            if e["account_archived"] or e["category_archived"]:
                continue
            t = totals.setdefault(e["currency"], dict(
                salary=Decimal(0), contributions=Decimal(0), out=Decimal(0),
                actual=Decimal(0), remaining=Decimal(0), accounts={}, funding={},
                savings=Decimal(0), investments=Decimal(0), transfers=Decimal(0)))
            f = t["funding"].setdefault(e["account"], dict(name=e["account_name"],
                income=Decimal(0), contributions=Decimal(0), outgoing=Decimal(0),
                incoming=Decimal(0), transfers=Decimal(0)))
            amount = e["amount"]
            t["envelopes"] = t.get("envelopes",Decimal(0)) + amount
            f["envelopes"] = f.get("envelopes",Decimal(0)) + amount
            t["out"] += amount
            f["outgoing"] += amount
            t["actual"] += e["spent"]
            t["remaining"] += max(Decimal(0),e["remaining"])
    for t in totals.values():
        t.setdefault("envelopes",Decimal(0))
        t["free"] = t["salary"] + t["contributions"] - t["out"]
        t["variance"] = t["actual"] + t["remaining"] - t["out"]
        for f in t["funding"].values():
            f.setdefault("envelopes",Decimal(0))
            f["required"] = max(Decimal(0), f["outgoing"] + f["transfers"] - f["income"] - f["contributions"] - f["incoming"])
            f["net"] = f["income"] + f["contributions"] + f["incoming"] - f["outgoing"] - f["transfers"]
    return dict(
        lines=sorted(lines, key=lambda x: (x["kind"]!="Salaire",x["when"])),
        cycle=settings, cycle_start=start.isoformat(), cycle_end=(end-timedelta(days=1)).isoformat(),
        totals=totals,
        treasury=treasury(db,owner,lines,start.isoformat(),end.isoformat()) if use_cycle else [],
        migrated=db.execute("""SELECT r.name,m.* FROM recurring_end_migration m JOIN recurring r ON r.id=m.item
            WHERE r.owner=? AND m.extra_dates!=''""",(owner,)).fetchall(),
        kinds=KINDS,
        accounts=db.execute(
            """SELECT id,name,currency FROM manual_account
                    WHERE owner=? AND archived=0 AND kind NOT IN ('Dette','Crédit','Dette personnelle','Créance personnelle')""",
            (owner,),
        ).fetchall(),
    )

def execution_adjustment(db, owner, account, latest, today):
    """Unmatched manual executions not yet included in the balance reference."""
    adjustment=Decimal(0)
    executions=db.execute("""SELECT x.*,r.account,r.destination,r.kind FROM occurrence_execution x
        JOIN recurring r ON r.id=x.item JOIN confirmed_occurrence c ON c.item=x.item AND c.period=x.period
        WHERE r.owner=? AND (r.account=? OR r.destination=?) AND x.executed>=? AND x.executed<=?""",
        (owner,account,account,latest["valued"],today)).fetchall()
    for x in executions:
        source=x["account"]==account
        if not source and x["kind"] not in ("Virement interne","Épargne"):
            continue
        mark=x["source_mark"] if source else x["destination_mark"]
        if x["executed"]==latest["valued"] and mark is not None and mark!=latest["id"]:
            continue
        if payments(db,x["item"],x["period"]):
            continue
        row=next((r for r in occurrences(db,owner,x["period"]) if r["id"]==x["item"]),None)
        if row is None:
            continue
        amount=Decimal(row["amount"])
        adjustment += amount if not source or x["kind"] in ("Salaire","Contribution") else -amount
    return adjustment


def treasury(db, owner, lines, start, end, today=None):
    """Project remaining flows from the current real balance, never mutate it."""
    from .accounts import overview, NON_CASH
    today = today or date.today().isoformat()
    if not start <= today < end:
        return []
    from . import envelopes
    period=cycle_month(date.fromisoformat(today),cycle_settings(db,owner))
    provisions={}
    envelope_rows={}
    for e in envelopes.view(db,owner,period)["rows"]:
        envelope_rows.setdefault(e["account"], []).append(e)
        provisions[e["account"]]=provisions.get(e["account"],Decimal(0))+e["provision"]
    result = {}
    for a in overview(db,owner)["rows"]:
        if a["archived"] or a["kind"] in NON_CASH:
            continue
        result[a["id"]] = dict(id=a["id"],name=a["name"],currency=a["currency"],
            balance=a["estimated_balance"],bank_balance=a["balance"],pending_expenses=a["pending_expenses"],envelope_provision=provisions.get(a["id"],Decimal(0)),envelope_rows=envelope_rows.get(a["id"],[]),reference=a["latest"]["valued"],events=[],days=[], contributions=Decimal(0), incoming_transfers=Decimal(0),
            saving=Decimal(0),plans=Decimal(0),fixed=Decimal(0),variable=Decimal(0),investments=Decimal(0),transfers=Decimal(0),income=Decimal(0))
    for r in lines:
        if not r["enabled"] or r["account"] not in result:
            continue
        a=result[r["account"]]
        amount=r["remaining"]
        when=max(today,r["when"])
        if not amount:
            # Only a confirmed journal pair proves receipt on the destination.
            if r["kind"] in ("Virement interne","Épargne") and r["destination"] in result and r["linked"]:
                debit = r["linked"][0]
                if not debit["category"].startswith("Interne #"):
                    target = result[r["destination"]]
                    transit = abs(Decimal(debit["amount"]))
                    target["events"].append(dict(when=when,name=r["name"]+" · en transit",
                                                 kind=r["kind"],amount=transit,overdue=r["when"]<today))
                    target["income"] += transit
                    target["incoming_transfers"] += transit
            continue
        incoming=r["kind"] in ("Salaire","Contribution")
        a["events"].append(dict(when=when,name=r["name"],kind=r["kind"],amount=amount if incoming else -amount,overdue=r["when"]<today,operation=r))
        key="income" if incoming else "transfers" if r["kind"]=="Virement interne" else "investments" if r["kind"] in ("Épargne","Plan d’épargne") else "variable" if r["variable"] else "fixed"
        a[key]+=amount
        if r["kind"]=="Contribution":
            a["contributions"]+=amount
        if key=="investments":
            a["plans" if r["kind"]=="Plan d’épargne" else "saving"] += amount
        if r["kind"] in ("Virement interne","Épargne") and r["destination"] in result:
            target=result[r["destination"]]
            if target["currency"]==a["currency"]:
                target["events"].append(dict(when=when,name=r["name"],kind=r["kind"],amount=amount,overdue=r["when"]<today))
                target["income"]+=amount
                target["incoming_transfers"]+=amount
    for a in result.values():
        balance=a["balance"]
        a["minimum"]=balance
        a["shortfall_date"]=today if balance<0 else None
        a["events"].sort(key=lambda e:(e["when"],e["amount"]>0,e["name"]))
        cursor=date.fromisoformat(today)
        while cursor.isoformat()<end:
            stamp=cursor.isoformat()
            for e in a["events"]:
                if e["when"]==stamp:
                    balance+=e["amount"]
                    e["balance"]=balance
                    a["minimum"]=min(a["minimum"],balance)
                    if balance<0 and a["shortfall_date"] is None:
                        a["shortfall_date"]=stamp
            a["days"].append(dict(date=stamp,balance=balance))
            cursor+=timedelta(days=1)
        a["reserved"]=a["fixed"]+a["variable"]+a["investments"]+a["transfers"]+a["envelope_provision"]
        a["available"]=a["balance"]-a["reserved"]
        a["reserve_shortfall"]=max(Decimal(0),-a["available"])
        a["closing"]=balance-a["envelope_provision"]
        a["shortfall"]=max(Decimal(0),-a["minimum"])
    return list(result.values())
