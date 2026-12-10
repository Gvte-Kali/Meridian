import csv
from decimal import Decimal
from io import StringIO
from pathlib import Path

import pytest

from engine.trade_republic import HEADERS, decimal_field, parse, reconstruct, trade_cash
from engine.workspace import isin_valid

FIXTURE = Path(__file__).parent / "fixtures" / "trade_republic_fr.csv"


def parsed(text=None):
    return parse(FIXTURE.read_text() if text is None else text, isin_valid)


def changed(**updates):
    buffer = StringIO()
    reader = csv.DictReader(FIXTURE.open())
    writer = csv.DictWriter(buffer, fieldnames=HEADERS, quoting=csv.QUOTE_ALL)
    writer.writeheader()
    for index, row in enumerate(reader):
        writer.writerow({**row, **updates} if index == 0 else row)
    return buffer.getvalue()


def test_fractional_sorted_financial_rows_and_private_fields():
    events, errors = parsed()
    assert not errors
    assert len(events) == 10
    assert [row["datetime"] for row in events] == sorted(row["datetime"] for row in events)
    buy = next(event for event in events if event["type"] == "BUY")
    assert buy["shares"] == "1.1234567891"
    assert buy["price"] == "100.1234567891"
    assert buy["fee"] == "-1"
    assert trade_cash(buy) == Decimal("-113.48")
    assert buy["datetime"].endswith(".123456789000Z")
    assert all(not {"description","name","counterparty_name","counterparty_iban",
                    "payment_reference","mcc_code"}.intersection(event) for event in events)
    assert "PRIVATE-FAKE" not in repr(events)


def test_partial_complete_sales_and_separate_accounts():
    events, _ = parsed()
    before_last_sale = [event for event in events if event["transaction_id"].endswith(("0001", "0002"))]
    partial, = reconstruct(before_last_sale)["positions"]
    assert partial["quantity"] == Decimal("0.6234567891")
    assert partial["cost"] > 0
    assert partial["realized"] > 0
    state = reconstruct(events)
    position, = state["positions"]
    assert position["account_type"] == "PEA"
    assert position["quantity"] == 0
    assert position["cost"] == 0
    assert position["realized"] == Decimal("13.96")
    assert position["fees"] == Decimal("-3")
    assert position["taxes"] == Decimal("-0.2")
    assert {row["account_type"] for row in state["cash"]} == {"DEFAULT", "PEA"}
    assert state["matched_pairs"] == 1
    default = next(row for row in state["cash"] if row["account_type"] == "DEFAULT")
    assert default["identified_deposits"] == Decimal("200")
    assert default["internal_transfers"] == Decimal("-75")
    assert default["spending"] == Decimal("-9.5")
    assert default["rewards"] == Decimal("10")
    assert default["unresolved_transfers"] == Decimal("9")


def test_unknown_transfer_is_not_an_apport_and_ambiguous_stays_unmatched():
    events, _ = parsed()
    incoming = next(event for event in events if event["type"] == "TRANSFER_IN")
    events.append({**incoming, "transaction_id": "differente"})
    result = reconstruct(events)
    assert result["matched_pairs"] == 0
    assert sum(row["identified_deposits"] for row in result["cash"]) == Decimal("200")


def test_missing_acquisitions_do_not_invent_cost():
    events, _ = parsed()
    history = [event for event in events if event["type"] != "BUY"]
    position, = reconstruct(history)["positions"]
    assert position["quantity"] < 0 and position["incomplete"]
    assert position["cost"] is None and position["realized"] is None


def test_repeated_csv_rows_and_conflicting_uuid():
    original = FIXTURE.read_text()
    duplicate = original + original.splitlines()[1] + "\n"
    events, issues = parsed(duplicate)
    assert len(events) == 10 and not issues
    writer = StringIO()
    row = next(csv.reader([original.splitlines()[1]]))
    row[10] = "60.23"
    csv.writer(writer).writerow(row)
    events, issues = parsed(original + writer.getvalue())
    assert len(events) == 10
    assert issues[0]["reason"] == "UUID en conflit dans le fichier"


@pytest.mark.parametrize(("updates", "reason"), [
    ({"type":"DIVIDEND_PRIVATE-FAKE"},"Type de transaction inconnu"),
    ({"symbol":"US0378331004"},"ISIN invalide"),
    ({"shares":"0.5"},"Signe"),
    ({"amount":""},"Montant déclaré manquant"),
    ({"datetime":"2026-12-10T10:00:00+02:00"},"Horodatage UTC"),
])
def test_bad_row_explicit_and_redacted(updates, reason):
    _, issues = parsed(changed(**updates))
    assert reason in issues[0]["reason"]
    assert "PRIVATE-FAKE" not in repr(issues)


def test_exact_headers_and_numeric_precision():
    with pytest.raises(ValueError, match="En-têtes"):
        parsed(FIXTURE.read_text().replace('"datetime"', '"timestamp"', 1))
    value = "12345678901234567890.1234567891"
    assert decimal_field(value) == value
