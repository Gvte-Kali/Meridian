"""Civil month boundaries. No dependency on salary cycles."""
import calendar
from datetime import date


def month_end(month):
    first = date.fromisoformat(month + "-01")
    if first.isoformat()[:7] != month:
        raise ValueError("Mois de fin invalide.")
    return first.replace(day=calendar.monthrange(first.year, first.month)[1])


def parse(form):
    if form.get("unlimited") == "yes":
        return None
    if "end_month" in form:
        return month_end(form["end_month"])
    if form.get("ends"):  # Old creation forms only.
        return month_end(date.fromisoformat(form["ends"]).isoformat()[:7])
    if form["action"] in ("plan_duration", "saving_duration"):
        raise ValueError("Sélectionnez un mois ou Sans date de fin.")
    return None


def migrate(db, table, additional):
    # Table names are internal constants, never form fields.
    assert table in ("recurring", "saving_plan")
    audit = table + "_end_migration"
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (audit,)).fetchone():
        return
    db.execute(f"""CREATE TABLE {audit}(
        item INTEGER PRIMARY KEY REFERENCES {table}(id),
        previous TEXT NOT NULL, inclusive TEXT NOT NULL, extra_dates TEXT NOT NULL)""")
    for row in db.execute(f"SELECT * FROM {table} WHERE ends IS NOT NULL").fetchall():
        old = date.fromisoformat(row["ends"])
        end = month_end(row["ends"][:7])
        if old == end:
            continue
        extra = additional(row, old, end)
        db.execute(f"INSERT INTO {audit} VALUES(?,?,?,?)",
                   (row["id"], row["ends"], end.isoformat(), ", ".join(extra)))
        db.execute(f"UPDATE {table} SET ends=? WHERE id=?", (end.isoformat(), row["id"]))


def validate(row, end, form):
    if form.get("previous_end", "") != (row["ends"] or ""):
        raise ValueError("Durée déjà modifiée. Rechargez la page.")
    if not end:
        return
    if end.isoformat() < row["starts"]:
        raise ValueError("La fin précède le début.")
    if (not row["ends"] or end.isoformat() < row["ends"]) and end < date.today():
        raise ValueError("Impossible de retirer des échéances passées.")
