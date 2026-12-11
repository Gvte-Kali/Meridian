"""Database-backed fee versions, tax versions and personal simulations."""
from datetime import date
from decimal import Decimal
from urllib.parse import urlsplit

from psycopg import sql
from psycopg.types.json import Jsonb

from . import profitability as calc, profiles

TABLES = {"fees": "broker_fee_schedule", "tax": "tax_rule_version"}


def json_decimal(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, dict):
        return {key: json_decimal(item) for key,item in value.items()}
    if isinstance(value, (tuple,list)):
        return [json_decimal(item) for item in value]
    return value


def versions(conn, kind):
    query = sql.SQL("""
        SELECT id,name,effective_on::text,source_url,checked_on::text,parameters
        FROM meridian.{} ORDER BY effective_on DESC,id DESC
    """).format(sql.Identifier(TABLES[kind]))
    keys = ("id","name","effective_on","source_url","checked_on","parameters")
    return [dict(zip(keys,row)) for row in conn.execute(query)]


def save_version(conn, kind, data):
    if kind not in TABLES:
        raise ValueError("Invalid version type.")
    name = profiles.clean(data.get("name", ""),80)
    source = profiles.clean(data.get("source_url", ""),500)
    parts = urlsplit(source)
    if not name or parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("Enter a version name and an HTTPS source URL.")
    effective, checked = (date.fromisoformat(data[key]) for key in ("effective_on","checked_on"))
    if checked > date.today():
        raise ValueError("The verification date cannot be in the future.")
    if kind == "fees":
        parameters = {}
        for order in calc.ORDER_TYPES:
            parameters[order] = {
                name: calc.number(data, f"{order}_{name}", upper=Decimal(90) if name.endswith("percent") else Decimal("1000000000"))
                for name in calc.FEE_FIELDS
            }
    else:
        parameters = {key: calc.rule_percent(data,key) for key in calc.TAX_FIELDS}
        if max(parameters["cto_income"] + parameters["cto_social"],
               parameters["pea_early_income"] + parameters["pea_social"]) >= 100:
            raise ValueError("Combined tax rates must be below 100%.")
    conn.execute(sql.SQL("""
        INSERT INTO meridian.{} (name,effective_on,source_url,checked_on,parameters)
        VALUES (%s,%s,%s,%s,%s)
    """).format(sql.Identifier(TABLES[kind])), (name,effective,source,checked,Jsonb(json_decimal(parameters))))


def applicable(conn, kind, value, day):
    if not value:
        return None
    key = profiles.identifier(value)
    record = next((item for item in versions(conn,kind) if item["id"] == key), None)
    if not record or record["effective_on"] > day.isoformat():
        raise ValueError("The selected version is unavailable on the scenario date.")
    if record["name"] == "France · 2026" and day.year != 2026:
        raise ValueError("Choose a tax version for the scenario year.")
    return record


def simulate(conn, scope, fields):
    day = date.fromisoformat(fields.get("date") or date.today().isoformat())
    fields = {**fields,"date":day.isoformat()}
    fee_version, tax_version = (applicable(conn,kind,fields.get(kind + "_version"),day)
                                for kind in ("fees","tax"))
    fees = fee_version["parameters"] if fee_version else None
    tax = tax_version["parameters"] if tax_version else None
    result = calc.calculate(fields,fees,tax)
    comparison = fields.get("comparison")
    if comparison == "capital":
        result["capital_comparison"] = calc.compare_capital(fields,fees,tax)
    elif comparison == "account":
        result["account_comparison"] = {
            account: calc.calculate({**fields,"account":account},fees,tax,include_chart=False)
            for account in calc.ACCOUNT_TYPES[1:]
        }
    elif comparison == "execution":
        result["execution_comparison"] = {
            order: calc.calculate({**fields,"order":order},fees,tax,include_chart=False)
            for order in calc.ORDER_TYPES if order != "scheduled" or fields.get("scheduled_confirmed") == "yes"
        }
    references = {
        "fees": fee_version and fee_version["name"], "tax": tax_version and tax_version["name"],
    }
    output = {"calculation":json_decimal(result),"versions":references,"currency":fields.get("currency") or "EUR"}
    if fields.get("save") == "yes":
        name = profiles.clean(fields.get("name", ""),80)
        if not name:
            raise ValueError("Enter a simulation name.")
        if fields.get("portfolio"):
            profiles.portfolio_id(conn,scope,fields["portfolio"])
        assumptions = {key:value for key,value in fields.items() if key not in ("csrf","save","token","profile")}
        conn.execute("""
            INSERT INTO meridian.profitability_simulation (profile_id,name,assumptions,results)
            VALUES (%s,%s,%s,%s)
        """, (scope,name,Jsonb(assumptions),Jsonb(output)))
    return output


def saved(conn, scope):
    return [{"id":key,"name":name,"at":at,"assumptions":assumptions,"results":results}
            for key,name,at,assumptions,results in conn.execute("""
                SELECT id,name,created_at::text,assumptions,results
                FROM meridian.profitability_simulation WHERE profile_id=%s ORDER BY id DESC LIMIT 50
            """, (scope,))]
