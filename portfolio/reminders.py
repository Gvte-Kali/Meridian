"""Opt-in local reminders. No network calls."""

import logging
from contextlib import closing
from datetime import UTC, datetime, time, timedelta, date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from . import admin, schedule


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS reminder_rule(
        actor INTEGER NOT NULL REFERENCES login_user ON DELETE CASCADE,
        owner INTEGER NOT NULL REFERENCES profile, item INTEGER NOT NULL,
        enabled INTEGER NOT NULL, zone TEXT NOT NULL, clock TEXT NOT NULL, delays TEXT NOT NULL,
        PRIMARY KEY(actor,owner,item))""")
    db.execute("""CREATE TABLE IF NOT EXISTS reminder(
        actor INTEGER NOT NULL REFERENCES login_user ON DELETE CASCADE,
        item INTEGER NOT NULL REFERENCES recurring, due TEXT NOT NULL, delay INTEGER NOT NULL,
        amount TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP,
        dismissed INTEGER DEFAULT 0, visible INTEGER DEFAULT 1,
        PRIMARY KEY(actor,item,due,delay))""")


def save(db, owner, actor, form):
    if str(owner) != form["scope_profile"]:
        raise ValueError("Profil modifié.")
    item = form["item"]
    if (
        item != "0"
        and not db.execute(
            """SELECT 1 FROM recurring
            WHERE owner=? AND id=? AND kind!='Salaire'""",
            (owner, item),
        ).fetchone()
    ):
        raise ValueError("Échéance inconnue.")
    if form["action"] == "dismiss":
        db.execute(
            """UPDATE reminder SET dismissed=1
            WHERE actor=? AND item=? AND due=? AND delay=?""",
            (actor, item, form["due"], form["delay"]),
        )
        return
    if form.get("inherit") == "yes" and item != "0":
        db.execute(
            "DELETE FROM reminder_rule WHERE actor=? AND owner=? AND item=?",
            (actor, owner, item),
        )
        return
    try:
        zone = form["zone"].strip()
        ZoneInfo(zone)
        clock = datetime.strptime(form["clock"], "%H:%M").strftime("%H:%M")
        delays = sorted(set(int(x) for x in form["delays"].split(",")))
        if delays[0] < 0 or delays[-1] > 90 or len(delays) > 16:
            raise ValueError
    except (ValueError, ZoneInfoNotFoundError, OSError):
        raise ValueError(
            "Vérifiez le fuseau, l’heure et les délais (0 à 90 jours, 16 valeurs maximum)."
        ) from None
    db.execute(
        """INSERT INTO reminder_rule VALUES(?,?,?,?,?,?,?)
        ON CONFLICT(actor,owner,item) DO UPDATE SET enabled=excluded.enabled,
        zone=excluded.zone,clock=excluded.clock,delays=excluded.delays""",
        (
            actor,
            owner,
            item,
            int(form.get("enabled") == "yes"),
            zone,
            clock,
            ",".join(map(str, delays)),
        ),
    )


def tick(db, now):
    rules = {}
    for r in db.execute(
        """SELECT r.* FROM reminder_rule r JOIN login_user u ON r.actor=u.id
            JOIN profile p ON p.id=r.owner WHERE u.enabled=1 AND p.archived=0"""
    ):
        rules.setdefault((r["actor"], r["owner"]), {})[r["item"]] = r
    active = {}
    for (actor, owner), prefs in rules.items():
        default = prefs.get(0)
        if not default or not default["enabled"]:
            continue
        first = now.date() - timedelta(days=1)
        months = sorted(
            {(first + timedelta(days=i)).isoformat()[:7] for i in range(93)}
        )
        for month in months:
            for r in schedule.occurrences(db, owner, month):
                rule = prefs.get(r["id"], default)
                if (
                    not rule["enabled"]
                    or not r["enabled"]
                    or r["entry"]
                    or r["kind"] in ("Salaire","Contribution")
                    or db.execute("SELECT 1 FROM confirmed_occurrence WHERE item=? AND period=?", (r["id"],month)).fetchone()
                ):
                    continue
                _, _, remaining = schedule.settlement(r, schedule.payments(db,r["id"],month))
                if not remaining:
                    continue
                due = schedule.due(month, r["due"])
                if due.isoformat() < r["starts"] or (
                    r["ends"] and due.isoformat() > r["ends"]
                ):
                    continue
                local = now.astimezone(ZoneInfo(rule["zone"]))
                left = (due - local.date()).days
                if left < 0:
                    continue
                delays = [int(x) for x in rule["delays"].split(",")]
                eligible = [
                    d
                    for d in delays
                    if d > left
                    or (d == left and local.time() >= time.fromisoformat(rule["clock"]))
                ]
                if eligible:
                    active[(actor, r["id"], due.isoformat(), min(eligible))] = str(remaining)
    for row in db.execute(
        "SELECT actor,item,due,delay FROM reminder WHERE visible=1"
    ).fetchall():
        if tuple(row) not in active:
            db.execute(
                "UPDATE reminder SET visible=0 WHERE actor=? AND item=? AND due=? AND delay=?",
                tuple(row),
            )
    for key, amount in active.items():
        db.execute(
            """INSERT INTO reminder(actor,item,due,delay,amount) VALUES(?,?,?,?,?)
            ON CONFLICT(actor,item,due,delay) DO UPDATE SET visible=1,amount=excluded.amount
            WHERE visible=0 OR amount!=excluded.amount""",
            (*key, amount),
        )


def view(db, owner, actor, now):
    prefs = {
        r["item"]: dict(r)
        for r in db.execute(
            "SELECT * FROM reminder_rule WHERE owner=? AND actor=?", (owner, actor)
        )
    }
    default = prefs.get(
        0, dict(enabled=0, zone="Europe/Paris", clock="09:00", delays="0,1,7")
    )
    alerts = []
    for row in db.execute(
        """SELECT n.*,r.name,a.name bank,a.currency FROM reminder n
        JOIN recurring r ON n.item=r.id JOIN manual_account a ON a.id=r.account
        WHERE n.actor=? AND r.owner=? AND n.visible=1 AND n.dismissed=0 ORDER BY n.due""",
        (actor, owner),
    ):
        rule = prefs.get(row["item"], default)
        left = (
            date.fromisoformat(row["due"])
            - now.astimezone(ZoneInfo(rule["zone"])).date()
        ).days
        if left >= 0 and default["enabled"] and rule["enabled"]:
            alerts.append(dict(row, left=left))
    return dict(prefs=prefs, default=default, alerts=alerts)


def worker(stop):
    while not stop.is_set():
        try:
            with closing(admin.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                tick(db, datetime.now(UTC))
        except Exception as exc:
            logging.error("Rappels indisponibles (%s)", type(exc).__name__)
        stop.wait(60)
